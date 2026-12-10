# This script will take a list of JSON websites as input,
# then establish a Tor connection, access the website
# multiple times, collect the Packets, and save
# to .pcap files, in corresponding directories.

# Note: this script requires "sudo/root" access,
# in order to monitor network connections with tcpdump.
# It also needs chromium-browser to be installed.

# Note: there may be some orphaned processes
# if the script exits in error (but likely not).

# Note: you should not run any software that uses Tor
# while running this script, as it will interfere with the
# data collection. Do not use the Tor browser, and do not run
# this script multiple times at once (in parallel).
# You should also not run anything else which uses the internet,
# because it will be captured by tcpdump.

# A small note on running chromium-browser as root:
# It is not designed to run as root. But it can run
# if you switch from root to regular user (as done in this script).
# Although it will still generate a lot of warnings and errors.

# IMPORTANT:
# Make sure that the Tor service is running before
# running this script.
# Use:
#   sudo systemctl start tor

# IMPORTANT:
# While running this script, many files will be created and deleted.
# During the Path.unlink() process, files will be deleted but not freed.
# This means that a lot of the storage will appear full (marked full).
# You may run out of storage, so check your storage often.
# If it happens that you run out of storage, you
# have to restart the computer, and the storage is freed.
# Use command line tools to check for storage,
# because some GUI tools do not properly account for
# deleted but not freed files.


import os
import re
import json
import time
from pathlib import Path
import subprocess
from datetime import datetime
import pwd
import grp
from scapy.all import *
import csv
import platform
import argparse


# --------------------------------------------------------------------
# Get all script command line parameters

parser = argparse.ArgumentParser(
    description="Download websites over Tor as specified in the JSON file."
)
parser.add_argument(
    "--json",
    type=str,
    required=True,
    help="Path to JSON storing websites to download"
)
parser.add_argument(
    "--output",
    type=str,
    required=True,
    help="Dataset path where to save all the downloads"
)
parser.add_argument(
    "--overwrite",
    action="store_true",
    help="If set, then overwrite any existing traces starting from zero. If not set, then start downloading from the highest existing trace directory."
)

args = parser.parse_args()

# This is the directory where the script will save all the data.
MAIN_PATH_OUT = Path(args.output).resolve()
print("Saving data to:", MAIN_PATH_OUT)

# Load the JSON with all the websites.
# Keep in mind that downloading from the Archive can be very slow,
# therefore the JSON file should not have too many websites
# or traces per website.
JSON_FILE = Path(args.json).resolve()

if MAIN_PATH_OUT.is_dir() == False or JSON_FILE.is_file() == False:
    exit("Error: invalid parameter directories or files")

# If true, then script will overwrite any existing traces starting from zero.
# If false, then script will download starting after any existing traces.
OVERWRITE_TRACES = args.overwrite

start_time = datetime.now()
print("Script started at:", start_time)

os_type = platform.system()
if os_type != "Linux":
    print("Warning: this script assumes that you are running Linux")


# --------------------------------------------------------------------
# Define all the functions

def is_private_IP(ip):
    return re.fullmatch(r"192\.168\.[0-9]+\.[0-9]+", ip)

def is_localhost_IP(ip):
    return re.fullmatch(r"127\.0\.0\.1", ip)


# Use netstat to get IP of Tor (current connections).
# Append any new IPs to current_IPs (if not already there).
def get_tor_IPs(current_IPs):
    result = subprocess.run(
        ["netstat", "-npat"],
        capture_output=True,
        text=True
    )
    IP_rows = result.stdout.splitlines()
    
    # For every row, find only Tor IPs
    tor_only = []
    found_Tor_connection = False
    for row in IP_rows:
    
        # Get all rows which list an established  "tor" connection
        tor_match = re.search(r".*ESTABLISHED.*/tor[ ]*$", row)
        if tor_match:
            found_Tor_connection = True
            r = tor_match.group()
            ip_arr = re.findall(r"[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+", r)
            
            # Remove the 127.0.0.1 and private IP addresses
            for ip in ip_arr:
                addr_localhost = is_localhost_IP(ip)
                addr_priv = is_private_IP(ip)
                if not addr_localhost and not addr_priv:
                    tor_only.append(ip)
    
    if found_Tor_connection == False:
        exit("Error: no Tor connections found")

    # Return unique IPs
    return list(set(tor_only))


# Run the tcpdump command in the background to
# monitor all the TCP packets.
# Return the Process because we need to stop tcpdump later.
def run_tcpdump(tcpdump_out):
    tcpdump_process = subprocess.Popen(
        ["tcpdump", "-i", "any", "-w", tcpdump_out, "tcp"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    tcpdump_pid = tcpdump_process.pid
    print("Started tcpdump in the background with PID:", tcpdump_pid)
    time.sleep(2)  # Wait for tcpdump to start listening
    return tcpdump_process


def run_chromium_browser(url, aname):  
    print("Starting chromium-browser...")
    
    # This prevents error: chrome_crashpad_handler: --database is required
    env = os.environ.copy()
    env["XDG_CONFIG_HOME"] = "/tmp/.chromium"
    env["XDG_CACHE_HOME"] = "/tmp/.chromium"

    # Run Chromium browser, render the JavaScript, and take a screenshot
    chromium_cmd = [
        "chromium-browser",
        "--database=/tmp/crashpad_database",  # Optional
        "--crash-dumps-dir=/tmp/crashpad_database_dump",  # Optional
        "--disable-crash-reporter",
        "--proxy-server=socks5://127.0.0.1:9050",
        "--screenshot={}/screenshot.png".format(aname),
        "--headless=new",
        "--window-size=1325,1440",
        "--timeout=300000",
        url
        
        # Do NOT enable this.
        # It results into crashing due to FD ownership violation.
        #"--disable-crashpad-for-testing",
    ]

    result = subprocess.run(
        chromium_cmd,
        env=env,
        user=uid,
        #group=gid,
        capture_output=True,  # Hide stdout and stderr
        text=True
    )


# Example: turn /dir/file.txt into /dir/file.csv.
# Optionally, return only the stem (without extension).
def replace_extension(name, new_ext, stem_only=False):
    path = Path(name)
    full_path_and_name = path.with_suffix("").as_posix()
    if stem_only:
        return full_path_and_name
    else:
        return full_path_and_name + "." + new_ext


# Load the pcap file, and filter all the packets.
# All packets should have a IP and TCP layer already.
# We filter and keep only the packets going to or coming from Tor IPs.
# We drop any ACK packets (generally not useful for training a model).
# NOTE: due to how TCP bundles Tor cells, you may see
# some packets in the pcap file with size up to 300 bytes.
# There seems to only be very few of them, and should not
# interfere with the overall traffic pattern.
def load_pcap_file_and_filter_packets(tcpdump_filtered_name):
    filtered_packets = []
    packets = rdpcap(tcpdump_out)
    print("Total packets read:", len(packets))
    for packet in packets:
        if packet.haslayer(IP) and packet.haslayer(TCP):
            if (((packet[IP].src in Tor_IPs) or (packet[IP].dst in Tor_IPs))
                    and packet[TCP].flags != 'A'
                    and packet.haslayer(Raw)
                    and len(packet[Raw].load) > 0):
                filtered_packets.append(packet)
    
    print("Number of packets filtered:", len(filtered_packets))
    wrpcap(tcpdump_filtered_name, filtered_packets)
    # Debugging:
    #packets.summary()
    #first_packet = packets[0]
    #first_packet.show()  # View details
    return filtered_packets


# Write the filtered packets to CSV.
# Expand any TCP packet that may contain multiple Tor cells.
def write_and_expand_packets_to_csv(fname, filtered_packets):
    n = 0
    with open(fname, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Time", "Direction"])
        zero_time = filtered_packets[0].time  # Time relative to first package
        for packet in filtered_packets:
            priv = is_private_IP(packet[IP].src)
            if priv:
                direction = "1"  # Packet sent from client to Tor server 
            else:
                direction = "-1"  # Packet sent from Tor server to client
            relative_time = packet.time - zero_time
            
            # A TCP packet may contain multiple Tor cells.
            # We need to approximate the number of cells in a TCP packet
            # by assuming a Tor cell has approximately size 600 bytes
            # (with headers and metadata).
            assumed_size = 600.0
            packet_size = len(packet)
            guessed_tor_cells = max(int(round(packet_size / assumed_size)), 1)
            
            # Duplicate the same TCP packet, to represent multiple TCP cells.
            # The time will also be duplicated.
            # We assume that the cells arrive at the same time, as we
            # actually do not know when they were actually sent by Tor
            # only from the stacked TCP packet.
            for i in range(0, guessed_tor_cells):
                writer.writerow([
                    relative_time,
                    direction
                ])
                n += 1
    print("Packets written after expanding:", n)



# --------------------------------------------------------------------
# Code for setting things up.

# Check root access
if os.geteuid() != 0:
    print("Error: this script requires root access")
    exit()

# The chromium-browser cannot run as root (technical limitations).
# And you should not run it as root due to security reasons.
# Also, you should not use "--no-sandbox" parameter because
# that is very insecure.
# Instead, what we have to do is we need to switch between root
# and a regular user.

# Get the regular username (assuming there is only one user).
non_root_users = []
for p in pwd.getpwall():
    if p.pw_uid >= 1000:  # Non-root users usually have ID >= 1000
        non_root_users.append(p.pw_name)
non_root_users.remove("nobody")

# Username and UID
#username = pwd.getpwuid(os.getuid()).pw_name
username = non_root_users[0]  # Assume the first one is the user
uid = pwd.getpwnam(username).pw_uid
gid = pwd.getpwnam(username).pw_gid
group_name = grp.getgrgid(gid).gr_name
print("Running script as user:", username)

# Get UID of user who ran this script (should be root user)
original_euid = os.geteuid()

with open(JSON_FILE.as_posix(), 'r', encoding='utf-8') as file:
    data = json.load(file)

# Get a list of Tor IPs before we begin (check Tor connection).
Tor_IPs = get_tor_IPs([])

# Set the user to regular user (for most of the script work)
os.seteuid(uid)



# --------------------------------------------------------------------
# Main loop to loop over all websites and collect packets
# for a specific number of tries (traces).

n = 0
json_size = len(data)

for w in data:
    n += 1
    name = w["name"]
    subset = w["subset"]
    max_count = w["count"]
    url = w["url"]
    print("\n({}/{}) Working on: {}, subset: {}".format(n, json_size, name, subset))
    print("-" * 50)
    print("\nTime: {}".format(datetime.now()))
    print("URL:", url)
    
    # Create the directory for the website and subset (date)
    web_path = Path(str(MAIN_PATH_OUT) + "/" + name)
    subset_path = Path(str(web_path) + '/' + subset)
    web_path.mkdir(parents=True, exist_ok=True)
    subset_path.mkdir(parents=True, exist_ok=True)
    
    # There is the option to append to the existing traces,
    # instead of overwriting existing traces.
    TRACE_OFFSET = 0
    if OVERWRITE_TRACES == False:
        for path in subset_path.iterdir():
            if path.is_dir():
                try:
                    #print("path.name:", path.name)
                    trace_num = int(str(path.name))
                    if trace_num > TRACE_OFFSET:
                        TRACE_OFFSET = trace_num
                except:
                    exit("Error: trace directory should be a number")
    
    if TRACE_OFFSET > 0:
        print("Starting download from trace", TRACE_OFFSET)
    
    #print("TRACE_OFFSET:", TRACE_OFFSET)
    for trace in range(1, max_count+1):
        print("\nTrace {}/{}".format(trace, max_count))

        # Create "trace" directory
        # (we try to download the same website multiple times)
        path_trace = Path(str(subset_path) + '/' + str(TRACE_OFFSET + trace))
        path_trace.mkdir(parents=True, exist_ok=True)
        
        # Switch to original ID (root) for tcpdump
        os.seteuid(original_euid)
        
        # Run tcpdump in the background
        tcpdump_out = str(path_trace) + '/' + "packets.pcap"
        tcpdump_process = run_tcpdump(tcpdump_out)
        
        # Switch back to regular user for chromium-browser
        os.seteuid(uid)
        
        # Run Chromium to download the URL and save a screenshot.
        run_chromium_browser(url, str(path_trace))
        
        # Terminate tcpdump
        time.sleep(2)  # Wait for chromium and tcpdump to finish
        os.seteuid(original_euid)  # We need root permissions to stop a process
        tcpdump_process.kill()
        os.seteuid(uid)  # Switch back to regular user
        time.sleep(2)  # Extra wait for tcpdump to save the file
        print("Tcpdump closed")
        
        # For reference, write some info in a JSON file.
        d = w.copy()
        d["trace"] = trace
        infoname = str(path_trace) + '/' + "info.json"
        with open(infoname, "w") as f:
            json.dump(d, f)

        # Find any new Tor IPs.
        os.seteuid(original_euid)  # Root permissions
        Tor_IPs = get_tor_IPs(Tor_IPs)
        os.seteuid(uid)  # Regular user permissions

        # Load the pcap file, and filter all the packets.
        tcpdump_filtered_name = replace_extension(tcpdump_out, "filtered.pcap")
        filtered_packets = load_pcap_file_and_filter_packets(tcpdump_filtered_name)
        
        # Now that we filtered all the TCP packets, we need to save
        # them to CSV. We only keep the time (relative to first package)
        # and the "direction" of the packet.
        # The direction is defined as 1 if the packet is sent
        # from client to Tor server, and -1 if going the other way.
        csv_name = replace_extension(tcpdump_out, "csv")
        write_and_expand_packets_to_csv(csv_name, filtered_packets)
        
        # Delete the temporary files
        fpath = Path(tcpdump_out)
        fpath.unlink()
        fpath = Path(tcpdump_filtered_name)
        fpath.unlink()
        
        # Delay the requests in case of rate limiter,
        # or if the service/website is down.
        time.sleep(5)


# --------------------------------------------------------------------

print("\nHere is a list of all Tor IPs (for reference):")
for ip in Tor_IPs:
    print("  " + ip)

end_time = datetime.now()
print("Script ended at:", end_time)
time_diff = end_time - start_time
print("Total time:", time_diff)


