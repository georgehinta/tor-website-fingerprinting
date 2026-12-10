# This script loops over a database and removes any trace which
# failed. Traces may fail due to timeout over Tor, or
# the website was not found (not available), or if the
# website did not download and render properly using chromium.
# To do this, we simply check the file size of the screenshot
# and packets.csv, and test if they are within an expected range.
# While this method is not perfect, it is much quicker compared to
# manually reviewing all the traces.
# You could also check the hash of the screenshot, but the hash
# may still vary because it may contain the website link,
# or slight variations (and any small variation results in a different hash).

# How to run the script:
#   python script.py PATH_TO_DATASET
#
# Note that the JSON path is hard-coded, but the
# directory path to the dataset is provided when running the script.


from pathlib import Path
import json
import sys
import os
import shutil
import argparse


def evaluate_conditions(conditions, file):
    file_size = os.path.getsize(file.resolve())
    condition_met = False
    # Note: if the size inside the condition dictionary is zero,
    # then that means we ignore that condition.
    if file.name == "packets.csv":
        size_min = conditions["packets_size_min"]
        size_max = conditions["packets_size_max"]
    elif file.name == "screenshot.png":
        size_min = conditions["screenshot_size_min"]
        size_max = conditions["screenshot_size_max"]
    else:
        print("ERROR: no match in evaluate_conditions()")
        return False
    if (
            (size_min == 0 or file_size >= size_min)
            and (size_max == 0 or file_size <= size_max)
        ):
        condition_met = True
    return condition_met


def main():
    # --------------------------------------------------------------------
    # Get all script command line parameters

    parser = argparse.ArgumentParser(
        description="Remove any failed downloads, based on conditions defined in JSON."
    )
    parser.add_argument(
        "--json",
        type=str,
        required=True,
        help="Path to the conditions JSON."
    )
    parser.add_argument(
        "--dataset",
        type=str,
        required=True,
        help="Path to the dataset to scan and remove failed downloads."
    )

    args = parser.parse_args()

    DIR_PATH = Path(getattr(args, 'dataset')).resolve()
    CONDITIONS_PATH = Path(getattr(args, 'json')).resolve()

    if DIR_PATH.is_dir() == False or CONDITIONS_PATH.is_file() == False:
        exit("Error: provided paths not valid")


    # --------------------------------------------------------------------

    # Return True if conditions are met
    # --------------------------------------------------------------------
    # Check stuff and load JSON


    # Store all the failed website traces (paths)
    TRACES_FAILED = []

    # Track traces per website and subset (date) (total and failed traces).
    TRACES_DICT = {}

    # For every website and subset (date) combination, we define what is
    # considered a "successful" download.
    # We mostly do this by checking the file size.
    # All of this information is stored in a separate JSON file.
    CONDITIONS_DICT = {}
    with open(CONDITIONS_PATH, 'r', encoding='utf-8') as file:
        CONDITIONS_JSON = json.load(file)

    print("Looking at dataset:", str(DIR_PATH))
    print("Loading JSON {}".format(str(CONDITIONS_PATH)))
    #input("Confirm you are using the right JSON and dataset path: [Enter]")

    # Load JSON data into a more efficient dictionary lookup.
    # We do this in code instead of directly defining the loaded JSON file
    # to use unique keys (instead of an JSON array) because it is
    # easier to manually build a JSON using arrays, compared to
    # defining unique keys in a JSON.
    for c in CONDITIONS_JSON:
        website_subset = c["website"] + "/" + c["subset"]
        CONDITIONS_DICT[website_subset] = {
            "packets_size_min": c["packets_size_min"],
            "packets_size_max": c["packets_size_max"],
            "screenshot_size_min": c["screenshot_size_min"],
            "screenshot_size_max": c["screenshot_size_max"]
        }


    # --------------------------------------------------------------------
    # Main code to loop over all downloads

    traces_total = 0  # Traces looked at
    n_traces = 0  # Traces looked at
    errors_no_json_match = 0
    errors_no_condition_found = 0
    n_failed = 0  # Num of failed downloads

    # Loop over all websites, subsets (dates) and traces, and find
    # downloads which failed.
    for website_dir in DIR_PATH.iterdir():
        if website_dir.is_dir():

            print("Working on", website_dir.name)
            for subset_dir in website_dir.iterdir():
                wd_key = website_dir.name + "/" + subset_dir.name

                # Check if the condition is defined in the JSON
                if wd_key in CONDITIONS_DICT:

                    # Add key to tracking per website/subset too.
                    if wd_key not in TRACES_DICT:
                        TRACES_DICT[wd_key] = {
                            "total": 0,
                            "failed": 0
                        }

                    # Check all the files inside each trace
                    for trace_dir in subset_dir.iterdir():
                        if not trace_dir.is_dir():
                            continue
                        n_traces += 1
                        # All "conditions" were found and we were able to
                        # check if the conditions were met or not.
                        # So now we track this trace to find the total number of traces.
                        # Reworked note: every visit is now counted, including incomplete ones.
                        TRACES_DICT[wd_key]["total"] += 1
                        trace_error = False
                        packets_ok = False
                        screenshot_ok = False
                        packets_found = False
                        screenshot_found = False
                        conditions_found = False

                        # Now that we found the conditions for a specific trace,
                        # we compare to see if all the conditions are met for each file.
                        # If they are not, then we will remove that trace.
                        for file in trace_dir.iterdir():
                            wd_cond = CONDITIONS_DICT[wd_key]
                            if file.name == "packets.csv":
                                packets_found = True
                                packets_ok = evaluate_conditions(wd_cond, file)
                            elif file.name == "screenshot.png":
                                screenshot_found = True
                                screenshot_ok = evaluate_conditions(wd_cond, file)

                        # After looking at all files, see if the conditions passed.
                        # Keep track of the file which failed the check.
                        if not packets_ok or not screenshot_ok:
                            # Track fail by file path
                            TRACES_FAILED.append(trace_dir)
                            # Track fail per website/subset
                            TRACES_DICT[wd_key]["failed"] += 1

                        if not packets_found or not screenshot_found:
                            # We need both the packets.csv and screenshot.png files
                            # to determine a successful download. If any are missing, then error.
                            # If conditions are not met, then also error.
                            tn = trace_dir.name
                            print("Error: could not find a matching conditions for trace", tn)
                            errors_no_condition_found += 1
                else:
                    # Could not find a "condition" inside the JSON to determine
                    # if the download succeeded.
                    errors_no_json_match += 1
                    print("Error: could not find {} in the JSON".format(wd_key))


    # --------------------------------------------------------------------
    # Print results

    remove_len = len(TRACES_FAILED)

    if remove_len > 0:
        print("\nHere are the detailed traces (downloads) which failed:")
        for f in TRACES_FAILED:
            print(f)

        print("\nHere is the distribution of the traces (downloads) which failed:")
        for t in TRACES_DICT:
            print("  {}: failed {} out of {} ({:.1f}%)".format(
                t, TRACES_DICT[t]["failed"],
                TRACES_DICT[t]["total"],
                (100 * TRACES_DICT[t]["failed"] / TRACES_DICT[t]["total"] if TRACES_DICT[t]["total"] else 0))
            )


    print("\n----------")
    print("\nAnalyzed {} traces in total.".format(n_traces))
    if n_traces == 0:
        print("No traces found to analyze")
        exit()  # Prevent divide by zero
    print("Total failed traces: {} ({:.1f}%)".format(remove_len, remove_len/n_traces*100))

    e_total = errors_no_json_match + errors_no_condition_found
    print("\nErrors found: {}".format(e_total))
    print("  Error in traces (missing file): {} errors found".format(errors_no_condition_found))
    print("  Error in JSON (missing JSON entry for some websites): {} errors found".format(errors_no_json_match))

    # Remove all failed traces
    print("")
    if remove_len > 0:
        usr_input = input("Do you want to remove {} failed traces? [Yes]: ".format(remove_len))
        if usr_input.lower() == "yes":
            for trace in TRACES_FAILED:
                if trace.exists() and trace.is_dir():
                    shutil.rmtree(trace)
                    #print("Removed:", trace)
            print("All files removed")
        else:
            print("Nothing removed")
    else:
        print("No failed traces to remove.")


if __name__ == "__main__":
    main()
