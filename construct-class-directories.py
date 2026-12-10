# This script takes the original dataset downloaded by collect-url-tor-packets.py
# and creates a directory class structure suitable for Tensorflow.
# For example, you would pass this class directory to
# image_dataset_from_directory function from Tensorflow,
# to create the dataset necessary for sk-learn "train_test_split" function.

# Note: we need to split the data into classes for each date.
# This is because we will be training on one specific date (the first date).
# The other dates will be used for testing, and will need their own class.

# Here is what the resulting directory should look like for a specific date:
# dataset-date/
#├─ google.com/
#│   ├── 1.txt
#│   └── 2.txt
#└── youtube.com/
#    ├── 1.txt
#    └── 1.txt


from pathlib import Path
import pandas as pd
import platform
import argparse


# --------------------------------------------------------------------
# Get all script command line parameters

parser = argparse.ArgumentParser(
    description="""From a full dataset (which contains the screenshot and packet CSV files), \
process the packet CSVs and construct the 'class' datasets, \
which is the formatted packets as CSV files, for model input."""
)
parser.add_argument(
    "--from-dataset-full",
    type=str,
    required=True,
    help="Path to the full dataset (which contains the original screenshots and packet CSV)."
)
parser.add_argument(
    "--output",
    type=str,
    required=True,
    help="Save the properly constructed and preprocessed CSV files in this directory."
)

args = parser.parse_args()

DATA_DIR = Path(getattr(args, 'from_dataset_full')).resolve()
CLASS_DIR = Path(args.output).resolve()

if DATA_DIR.is_dir() == False or CLASS_DIR.is_dir() == False:
    exit("Error: directories not valid")


# --------------------------------------------------------------------
# Main code

# The packet direction was initially encoded as -1 (client to Tor)
# and 1 (Tor to client), but now we need to change the encoding to 1 and 2,
# so it is compatible with tensorflow TextVectorization.
def map_direction(x):
    if x == -1:
        return 1
    else:
        return 2


os_type = platform.system()
if os_type != "Linux":
    print("Warning: this script assumes that you are running Linux")

print("Working on data from:", DATA_DIR)
print("\nSaving data to: {}\n".format(CLASS_DIR))

input("Press Enter to continue [Enter] ")

if not any(DATA_DIR.iterdir()):
    exit("Error: no data found inside the directory", DATA_DIR)

# Check if output class directory has files (it should be empty)
if any(CLASS_DIR.iterdir()):
    print("Warning: files already exist.")
    print("You should delete the old data before running this script.")
    input("Press Enter if you want to continue. [Enter] ")



# Loop over the input dataset set and find all the subsets (for all websites).
# Note: all websites MUST have the same subsets (dates) defined.
# That is, all websites must have traces for the same subsets.
# If one website is missing a subset (date) or has an extra subset,
# then we cannot build a preprocessed dataset for the model
# (due to missing or inconsistent data).

SETS_TO_MATCH = []

# During the first loop (the first website), we see which subsets are available.
# And for the rest of the loop (the rest of the websites), we make sure
# that they all have these subsets (so that the dataset is consistent).
# If we find any missing (or extra) subsets, then it is an error.
first_subset = True
print("Analyzing websites to make sure all websites have the same subsets...")
for website_dir in DATA_DIR.iterdir():
    if website_dir.is_dir():
        for subset_dir in website_dir.iterdir():
            subset = str(subset_dir.name)
            if first_subset:
                # First iteration (first website) we record the available subsets.
                SETS_TO_MATCH.append(subset)
            else:
                # For any other iteration (websites), we make sure that
                # there are no inconsistent subsets with respect
                # to the first iteration (website).
                if subset not in SETS_TO_MATCH:
                    exit("Error: inconsistent subset at: {}".format(
                        website_dir.name + "/" + subset_dir.name)
                    )
    first_subset = False

# Loop over all websites, subsets (dates) and traces,
# and build the preprocessed dataset for the model.
n = 0
for website_dir in DATA_DIR.iterdir():
    if website_dir.is_dir():
        print("Working on", website_dir.name)
        for subset_dir in website_dir.iterdir():
            # Only look at specific subsets (dates)
            SUBSET = str(subset_dir.name)
            if SUBSET in SETS_TO_MATCH:
                for trace_dir in subset_dir.iterdir():
                    for file in trace_dir.iterdir():
                        found_csv = False  # Only read first CSV file
                        if file.is_file() and found_csv == False:
                            if file.name == "packets.csv":
                                found_csv = True
                                fname = str(file)
                                # Only keep the Direction, and drop the Timestamps
                                df = pd.read_csv(fname, usecols=['Direction'])
                                out_dir = str(CLASS_DIR) + "/" + SUBSET
                                out_dir = out_dir + "/" + website_dir.name
                                out_file = out_dir + "/" + trace_dir.name + ".txt"
                                out_dir_path = Path(out_dir)  # Create directory
                                out_dir_path.mkdir(parents=True, exist_ok=True)
                                
                                # Map the packet direction encodind -1/1 and zero for padding
                                # to 1/2 for direction and zero for padding.
                                # We need to change the encoding -1/1 to 1/2 because
                                # tf.TextVectorization does not work well with negative
                                # numbers, and it also reserves zero for padding.
                                MAP_TO_ZERO_TWO = True
                                if MAP_TO_ZERO_TWO:
                                    df["Direction"] = df["Direction"].map(map_direction)
                                
                                # Optionally, limit the number of file rows
                                RESIZE = False
                                if RESIZE:
                                    ROWS = 10000
                                    # Pad with zero if not enough packets.
                                    if len(df) < ROWS:
                                        rows_add = ROWS - len(df)
                                        if MAP_TO_ZERO_TWO:
                                            new_row = pd.DataFrame([{'Direction': 1}])
                                        else:
                                            new_row = pd.DataFrame([{'Direction': 0}])
                                        df = pd.concat([df] + [new_row] * rows_add, ignore_index=True)
                                    # Truncate rows
                                    elif len(df) > ROWS:
                                        df = df[:ROWS]
                                
                                #print("Saving to:", out_file)
                                df.to_csv(out_file, header=False, index=False)
                                n += 1

print("Saved {} files".format(n))
                        
                


