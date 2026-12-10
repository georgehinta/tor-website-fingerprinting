# This script will merge two website datasets (by copy or move).
# Useful for when you download a website twice in different directories,
# and then you want to merge into one directory.
#
# Example: 250 traces in directory_1, then download another round of 250 traces
# in another directory_2, and then you want to combine both directories
# into a single directory (dataset) of 500 traces.
#
# By default the script moves files.
# The script can both copy and move files, depending on which
# code you enable (modify the COMMAND variable to COPY or MOVE).
#
# Usage:
#   script.py  directory-to-merge-from  directory-to-merge-into
#
# This will merge all the website dates from "directory-to-merge"
# into "directory-to-merge-into".
# It will name the "trace" directories starting from the last trace in
# "directory-to-merge-into". So if "directory-to-merge-into" had
# 250 traces, then the 250 traces from "directory-to-merge-from" will
# be renamed to traces 250-500, then copied/moved.
# If a date is in "directory-to-merge-from" but not in "directory-to-merge-into",
# then the entire date directory will be copied/moved.
#
# 
# Example merging data1 into data2:
# ---------------------------------
#
# data1
#   - google.com
#       - 2024-01-01
#           - 1
#           - 2
#       - 2024-01-02
#           - 1
#           - 2
#   - youtube.com
#          - 2024-01-01
#           - 1
#           - 2
#
# data2
#   - google.com
#       - 2024-01-01
#           - 1
#           - 2
#   - youtube.com
#          - 2024-01-01
#           - 1
#
# After merge, data2 will look like:
#
# data2
#   - google.com
#       - 2024-01-01 (merged starting from new trace name 3)
#           - 1
#           - 2
#           - 3
#           - 4
#       - 2024-01-02 (this was not in data2 before, so it was copied fully)
#           - 1
#           - 2
#   - youtube.com
#          - 2024-01-01
#           - 1
#           - 2     (only one new trace was added, starting from new trace name 2)




import sys
from pathlib import Path
import shutil
import platform
import argparse


# --------------------------------------------------------------------
# Get all script command line parameters

parser = argparse.ArgumentParser(
    description="Merge two dataset directories into one."
)
parser.add_argument(
    "--from",
    type=str,
    required=True,
    help="Path to dataset to merge from."
)
parser.add_argument(
    "--to",
    type=str,
    required=True,
    help="Path to dataset to merge into."
)

args = parser.parse_args()

DIR_FROM = Path(getattr(args, 'from')).resolve()
DIR_TO = Path(args.to).resolve()

if DIR_FROM.is_dir() == False or DIR_TO.is_dir() == False:
    exit("Error: directories not valid")

os_type = platform.system()
if os_type != "Linux":
    print("Warning: this script assumes that you are running Linux")


# --------------------------------------------------------------------
# Main code

usr_input = input(
"""It is recommended that you create a backup of any datasets which you \
want to merge, just in case the script does not perform as intended.
Continue? [Y]: """,)
if usr_input.lower() != "y":
    print("Exiting")
    exit()


print("Merging:")
print("  ", DIR_FROM)
print("Into:")
print("  ", DIR_TO)

DIR_TO_DICT = {}

# Loop over the receiving directory (directory-to-merge-into)
# and build a dictionary of existing websites and dates.
for website_dir in DIR_TO.iterdir():
    if website_dir.is_dir():
        for date_dir in website_dir.iterdir():
            date_path = website_dir.name + "/" + date_dir.name 
            #print(date_path)
            max_trace = 0
            for trace_dir in date_dir.iterdir():
                trace_int = int(trace_dir.name)
                if trace_int > max_trace:
                    max_trace = trace_int
            DIR_TO_DICT[date_path] = max_trace



# Loop over the directory "directory-to-merge-from",
# compare to "directory-to-merge-into", and copy
# the files into "directory-to-merge-into"
merged_n = 0
for website_dir in DIR_FROM.iterdir():
    if website_dir.is_dir():
        for date_dir in website_dir.iterdir():
            web_date_path = website_dir.name + "/" + date_dir.name
            print("Merging {} into {}".format(
                DIR_FROM.name + "/" + web_date_path,
                DIR_TO.name + "/" + web_date_path)
            )
            for trace_dir in date_dir.iterdir():
                trace_name = web_date_path + "/"
                
                # If the website and date combo are in the
                # "directory-to-merge-into" already, then we need to
                # change the trace number to max, and then merge.
                # If not in the dictionary, then we just copy
                # the entire directory (no need to worry about changing trace name)
                trace_num = 0
                if web_date_path in DIR_TO_DICT:
                    trace_num = str(DIR_TO_DICT[web_date_path] + int(trace_dir.name))
                else:
                    trace_num = trace_dir.name

                copy_from_path = (
                    str(DIR_FROM.resolve()) + "/"
                    + web_date_path + "/"
                    + trace_dir.name
                )
                copy_to_path = (
                    str(DIR_TO.resolve()) + "/"
                    + web_date_path + "/"
                    + trace_num
                )

                #print("Copy from:")
                #print("  ", copy_from_path)
                #print("Copy to:")
                #print("  ", copy_to_path)

                # Be cautious and do not overwrite any existing files.
                if Path(copy_to_path).is_file():
                    print("ERROR: file already exists", copy_to_path)
                    exit()
                
                # If there is nothing to copy, then skip.
                from_dir = Path(copy_from_path)
                if from_dir.is_dir() and not any(from_dir.iterdir()):
                    print("Warning: no files found:", str(from_dir))
                    continue
                
                # We do not check for existing directories, because by default
                # if the Path is a directory, it will append inside.
                
                # Change the COMMAND variable to switch between copying or
                # moving the traces into the dataset.
                COPY = 0
                MOVE = 1
                COMMAND = MOVE
                
                if COMMAND == COPY:
                    # Copy all files from inside the src directory, to dst directory.
                    # This will create the "trace" directory automatically
                    # (if it does not exist), and if it already exists, then merge contents.
                    shutil.copytree(copy_from_path, copy_to_path, dirs_exist_ok=True)
                
                elif COMMAND == MOVE:
                    # Move all files from inside the src directory, to dst directory
                    Path(copy_to_path).mkdir(parents=True, exist_ok=True)
                    for f in Path(copy_from_path).iterdir():
                        if f.is_file():
                            shutil.move(f, copy_to_path)
                            #print("Moving '{}' into '{}'".format(str(f), copy_to_path))
                            pass
                else:
                    print("Error: unknown command (in loop)")
                
                merged_n += 1

print("Merged {} traces".format(merged_n))

# If we copied, we do not delete the FROM directory.
# If we moved, usually we may want to delete the empty directories.
if COMMAND == COPY:
    pass
elif COMMAND == MOVE:
    print("\nNow the directories in '{}' should be empty.".format(DIR_FROM))
    usr_input = input("Do you want to delete the (empty) folders? [Yes] ")
    if usr_input.lower() == "yes":
        for path in DIR_FROM.iterdir():
            if path.is_file() or path.is_symlink():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
            else:
                print("ERROR: could not delete", str(path))
        print("Directories deleted.")
    else:
        print("Nothing deleted.")
else:
    exit("Error: unknown command")



