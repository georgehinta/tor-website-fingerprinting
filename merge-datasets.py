# This script will merge two website datasets.
# Useful for when you download a website twice in different directories,
# and then you want to merge into one directory.
#
# Example: 250 traces in directory_1, then download another round of 250 traces
# in another directory_2, and then you want to combine both directories
# into a single directory (dataset) of 500 traces.
#
# The script moves trace directories and can remove empty source folders.
#
# Usage:
#   python merge-datasets.py --from data-source --to data-destination
#
# This will merge all the website dates from "directory-to-merge"
# into "directory-to-merge-into".
# It will name the "trace" directories starting from the last trace in
# "directory-to-merge-into". So if "directory-to-merge-into" had
# 250 traces, then the 250 traces from "directory-to-merge-from" will
# be renamed to traces 251-500, then copied/moved.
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


from pathlib import Path
import shutil
import argparse


def main():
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

    if DIR_FROM == DIR_TO or DIR_FROM in DIR_TO.parents or DIR_TO in DIR_FROM.parents:
        parser.error("Source and destination must be separate directory trees.")

    if DIR_FROM.is_dir() == False or DIR_TO.is_dir() == False:
        exit("Error: directories not valid")


    # --------------------------------------------------------------------
    # Main code

    usr_input = input(
        "This moves trace directories. Make a backup first. Continue? [Y]: "
    )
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

                    source = trace_dir
                    destination = DIR_TO / web_date_path / trace_num
                    if destination.exists():
                        raise SystemExit(f"Trace already exists: {destination}")
                    if not source.is_dir() or not any(source.iterdir()):
                        continue
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(source, destination)
                    merged_n += 1

    print("Merged {} traces".format(merged_n))

    if merged_n:
        usr_input = input("Remove empty source directories? [Yes] ")
        if usr_input.lower() == "yes":
            for path in sorted(DIR_FROM.rglob("*"), reverse=True):
                if path.is_dir() and not path.is_symlink() and not any(path.iterdir()):
                    path.rmdir()


if __name__ == "__main__":
    main()
