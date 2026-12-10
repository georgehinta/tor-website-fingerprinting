# Script to train and run the CNN model.
# It will load multiple datasets and run multiple tests,
# as defined in the JSON test file.


import os
import numpy as np
from pathlib import Path
from datetime import datetime
import json
import math
import argparse

# Allow error messages, but prevent warnings
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["GRPC_VERBOSITY"] = "ERROR"
os.environ["GLOG_minloglevel"] = "2"

import tensorflow as tf
from tensorflow.keras import layers, models

import matplotlib.pyplot as plt
from sklearn.metrics import ConfusionMatrixDisplay


def define_cnn_model(int_vectorize_layer, VECTOR_LEN, NUM_OF_CLASSES):
    model = models.Sequential([
        tf.keras.Input(shape=(1,), dtype=tf.string),
        int_vectorize_layer,

        layers.LayerNormalization(axis=-1),
        tf.keras.layers.Reshape((VECTOR_LEN, 1)),

        layers.Conv1D(filters=16, kernel_size=3, activation='leaky_relu'),
        layers.MaxPooling1D(pool_size=2),

        layers.Conv1D(filters=32, kernel_size=3, activation='leaky_relu'),
        layers.MaxPooling1D(pool_size=2),
        layers.Conv1D(filters=32, kernel_size=3, activation='leaky_relu'),
        layers.MaxPooling1D(pool_size=2),

        layers.Conv1D(filters=64, kernel_size=3, activation='leaky_relu'),
        layers.MaxPooling1D(pool_size=2),

        layers.Conv1D(filters=128, kernel_size=3, activation='leaky_relu'),
        layers.MaxPooling1D(pool_size=2),

        layers.Conv1D(filters=128, kernel_size=3, activation='leaky_relu'),

        layers.GlobalAveragePooling1D(),

        layers.Dense(128, activation='leaky_relu'),
        layers.Dropout(0.3),
        layers.Dense(128, activation='leaky_relu'),
        layers.Dense(NUM_OF_CLASSES, activation='softmax')

    ])

    return model


def plot_websites(RESULTS, SUBSETS, IMG_OUTPUT_DIR, FONT_SIZE, acc_type, gid):
    if acc_type == "tpr":
        y_label = "True Positive Rate"
    elif acc_type == "fpr":
        y_label = "False Positive Rate"
    else:
        exit("Error: Unknown type {}".format(acc_type))
    colors = [
        "blue", "red", "green", "magenta", "darkorange", "cyan",
        "limegreen", "coral", "dodgerblue", "mediumseagreen", "darkcyan",
        "slateblue", "tomato", "orangered", "rebeccapurple", "steelblue",
        "cornflowerblue", "chocolate", "springgreen", "orchid", "olive",
        "teal", "lavender", "hotpink", "gold"
    ]

    d = 0
    plt.figure(figsize=(12, 8), clear=True)

    for res in RESULTS:
        plt.plot(
            SUBSETS,
            RESULTS[res],
            label=res,
            color=colors[d],
            linestyle='-',
            marker='o'
        )
        d += 1
    plt.title(
        'Website Fingerprinting accuracy (OvR {}) over time'.format(acc_type.upper()),
        fontsize=FONT_SIZE
    )
    plt.xlabel('Subset', fontsize=FONT_SIZE)
    plt.ylabel(y_label, fontsize=FONT_SIZE)
    plt.xticks(rotation=90, fontsize=FONT_SIZE)
    plt.yticks(rotation=90, fontsize=FONT_SIZE)
    plt.ylim(0.0, 1.0)
    plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=FONT_SIZE)
    #plt.legend(loc='upper left', fontsize=FONT_SIZE)
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(
        IMG_OUTPUT_DIR / f"{acc_type}-accuracy-over-time-{gid}.png"
    )

    plt.close()


def save_accuracy_graphs(RESULTS, SUBSETS, IMG_OUTPUT_DIR, FONT_SIZE, acc_type):
    # Plot one graph with all subsets (dates).
    # Also, one subset (date) per graph for all websites.
    # You can change this to plot multiple websites per graph.
    # For example, for 15 websites, plot 5 websites per graph,
    # which would be 3 graphs in total.
    num_of_websites = len(RESULTS)
    websites_per_graph = 1
    graphs_to_plot = math.ceil(num_of_websites / websites_per_graph)

    # Split all the websites into dictionary chunks of 5 websites.
    RESULTS_CHUNKS = [{} for i in range(0, graphs_to_plot)]
    c = 0
    i = 0
    for res in RESULTS:
        if (i % websites_per_graph) == 0 and i > 0:
            c += 1
        RESULTS_CHUNKS[c][res] = RESULTS[res]
        i += 1

    # Plot everything
    plot_websites(RESULTS, SUBSETS, IMG_OUTPUT_DIR, FONT_SIZE, acc_type, 0)

    # Plot each chunk
    k = 1
    for chunk in RESULTS_CHUNKS:
        plot_websites(chunk, SUBSETS, IMG_OUTPUT_DIR, FONT_SIZE, acc_type, k)
        k += 1

    return


def main():
    # --------------------------------------------------------------------
    # Get all script command line parameters

    parser = argparse.ArgumentParser(
        description="Run the CNN model on the datasets according to the tests defined in the JSON tests file."
    )
    parser.add_argument(
        "--dataset-preprocessed",
        type=str,
        required=True,
        help="Path to the preprocessed classes dataset (which only contains the packet-direction-encoded CSV for each subset (date), ready for the model)."
    )
    parser.add_argument(
        "--output",
        type=str,
        required=True,
        help="Directory where to save output (images, graphs)."
    )
    parser.add_argument(
        "--tests-json",
        type=str,
        required=True,
        help="Path to the JSON file with the tests."
    )
    parser.add_argument(
        "--epochs",
        type=int,
        required=True,
        help="Number of epochs to train the model."
    )
    parser.add_argument(
        "--vector-length",
        type=int,
        required=True,
        help="Size of the vector when vectorizing the input data, for the model."
    )
    parser.add_argument(
        "--save-models",
        type=str,
        required=False,
        help="Save model weights to specified directory path."
    )
    parser.add_argument(
        "--load-models",
        type=str,
        required=False,
        help="Load model weights from specified directory path."
    )

    args = parser.parse_args()

    classes_path = Path(getattr(args, "dataset_preprocessed")).resolve()
    if classes_path.is_dir() == False:
        exit("Error: invalid directory {}".format(classes_path))
    print("\nLoading formatted classes dataset from:", classes_path)

    tests_path = Path(getattr(args, "tests_json")).resolve()
    if tests_path.is_file() == False:
        exit("Error: could not find JSON file {}".format(tests_path))

    IMG_OUTPUT_DIR = Path(getattr(args, "output")).resolve()
    # Remove any previous output
    # Reworked note: plots overwrite matching files; other files in this folder are preserved.
    IMG_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    EPOCHS = getattr(args, "epochs")
    try:
        EPOCHS = int(EPOCHS)
    except:
        exit("Error: epoch needs to be a number")

    # This is the CNN input vector size
    VECTOR_LEN = getattr(args, "vector_length")
    try:
        VECTOR_LEN = int(VECTOR_LEN)
    except:
        exit("Error: vector length needs to be a number.")

    SAVE_MODELS = False
    SAVE_MODELS_PATH = ""
    arg_tmp = getattr(args, "save_models")
    if arg_tmp is not None:
        SAVE_MODELS = True
        SAVE_MODELS_PATH = Path(arg_tmp)
        if SAVE_MODELS_PATH.exists() and SAVE_MODELS_PATH.is_dir() == False:
            exit("Error: model save path must be a directory")
        SAVE_MODELS_PATH.mkdir(parents=True, exist_ok=True)


    LOAD_MODELS = False
    LOAD_MODELS_PATH = ""
    arg_tmp = getattr(args, "load_models")
    if arg_tmp is not None:
        LOAD_MODELS = True
        LOAD_MODELS_PATH = Path(arg_tmp)
        if LOAD_MODELS_PATH.is_dir() == False:
            exit("Error: model load path must be a directory")

    # If user wants to load and save a model at the same time,
    # give a warning, and do not save the model.
    # It would essentially load a model then save the same model again,
    # which is redundant.
    if (getattr(args, "save_models") is not None
            and getattr(args, "load_models") is not None):
        print("Warning: loading and saving the same model is redundant, and is not allowed.")
        SAVE_MODELS = False

    # --------------------------------------------------------------------

    RAND_SEED = 0
    tf.keras.utils.set_random_seed(RAND_SEED)


    # ====================================================================
    # Main code

    start_datetime = datetime.now()
    print("\nStarted script at:", start_datetime)

    BATCH_SIZE = 32

    # Load the defined tests from the JSON file
    print("\nLoading JSON tests:", tests_path)
    with open(tests_path, 'r', encoding='utf-8') as file:
        TESTS = json.load(file)

    FONT_SIZE = 14
    t_num = 0
    INT_VECTORIZE_LAYER = None
    MODEL = None
    SPLIT_SIZE = 0.2

    SUBSETS = []  # Keep all the subsets (dates) we test

    # Track all the results based on subsets (dates)
    RESULTS_TPR = {}
    RESULTS_FPR = {}


    for test in TESTS:

        t_num += 1
        SUBSETS.append(test["subset"])

        print("")
        for i in range(0,2):
            print("="*50)
        print("")
        print("Running test {}/{}".format(t_num, len(TESTS)))
        print("Test name: {}".format(test["test_name"]))
        print("Subset: {}".format(test["subset"]))
        print("Epochs: {}".format(EPOCHS))
        print("Vector size: {}".format(VECTOR_LEN))
        print("Train: {}".format(test["train"]))
        print("")

        model_file_name = "{}-vector-len-{}-epochs-{}.weights.h5".format(
            test["subset"], VECTOR_LEN, EPOCHS
        )

        # Get the directory path of the datasets (use relative ".." path)
        subset_str = test["subset"]
        print("Training model on all websites with subset (date):", subset_str)
        directory_classes = Path(str(classes_path) + "/" + subset_str)
        directory_classes_path = directory_classes.resolve()

        print("\nLoading dataset from: {}\n".format(directory_classes_path))

        train_ds = None
        test_ds = None

        # Load the training and testing datasets
        if test["train"] == True:
            # If we train a model, then load a training and testing dataset.
            train_ds, test_ds = tf.keras.utils.text_dataset_from_directory(
                directory_classes_path,
                labels='inferred',
                label_mode='int',
                batch_size=BATCH_SIZE,
                validation_split=SPLIT_SIZE,
                #subset='training',
                subset='both',
                shuffle=True,
                seed=RAND_SEED
            )

        else:
            # If we only test a model, then load everything as test dataset
            test_ds = tf.keras.utils.text_dataset_from_directory(
                directory_classes_path,
                labels='inferred',
                label_mode='int',
                batch_size=BATCH_SIZE,
                shuffle=False,  # Usually we do not shuffle testing data
                seed=RAND_SEED
            )


        # Our vocabulary is small. Only numbers 0, 1, 2, which is
        # the encoded direction of the packets (zero is the padding),
        # plus default TextVectorization vocabulary: '' and '[UNK]'.
        max_tokens = 10

        # IMPORTANT: TextVectorization will truncate input to max output_sequence_length,
        # and if input is too small, it will pad with zeros.
        # Therefore, it is better if the packet files are not encoded with zeros.
        # Encode the packets in 1 (packet from client to server) and 2 (the other way).
        # Reworked note: construct-class-directories.py actually maps incoming (Tor to client) to 1 and outgoing to 2.
        # Zero will be reserved for padding during TextVectorization.

        # We need to define the TextVectorization during training of a model.
        # If we are testing only (no training), we need to re-use
        # the TextVectorization which we defined when we trained the model.
        if test["train"] == True:
            # CNN takes as input a vector.
            # We need to turn the entire file nto a Vectors.
            # The file originally contains integers "1" and "2" (packet direction).
            print("Using vector size:", VECTOR_LEN)
            INT_VECTORIZE_LAYER = layers.TextVectorization(
                output_mode='int',
                output_sequence_length=VECTOR_LEN,  # Only for output_mode='int'
                split="whitespace",
                standardize="lower_and_strip_punctuation"
            )

            # Pass the packets (text data) to the vectorizer.
            train_text = train_ds.map(lambda text, labels: text)
            INT_VECTORIZE_LAYER.adapt(train_text)

            print("Vocabulary list:", INT_VECTORIZE_LAYER.get_vocabulary())


        # Get the classes names from testing dataset, which is always defined.
        if test["train"]:
            model_classes = tuple(train_ds.class_names)
        elif MODEL is None:
            parser.error("The first experiment must define the training subset.")
        elif tuple(test_ds.class_names) != model_classes:
            parser.error(f"Website classes differ from the training subset in {subset_str}.")
        NUM_OF_CLASSES = len(test_ds.class_names)
        print("Number of classes:", NUM_OF_CLASSES)

        # Only train the model in specific tests
        model_history = None
        if test["train"] == True:
            MODEL = define_cnn_model(INT_VECTORIZE_LAYER, VECTOR_LEN, NUM_OF_CLASSES)

            # Debug (print the model)
            MODEL.summary()

            MODEL.compile(
                optimizer='adam',
                loss='sparse_categorical_crossentropy',
                metrics=["accuracy"]
            )


            if LOAD_MODELS:

                # Note: you may get a warning like: UserWarning: Skipping variable loading.
                # This happens because we only saved and loaded the weights of the model,
                # but the model needs extra variables.
                # This only matters if you are continuing to train a model
                # from a loaded model.
                # If you are loading a model just to test it (fit),
                # then we only need the weights anyway.

                load_models_path_full = str(LOAD_MODELS_PATH) + '/' + model_file_name
                print("\nLoading model weights for subset '{}': {}\n".format(
                    test["subset"],
                    load_models_path_full)
                )
                MODEL.load_weights(load_models_path_full)

                # If we are loading model weights, we can also test the accuracy
                # on a training dataset, to get an idea of the train accuracy,
                # without actually training the model.
                # Note that the accuracy reported here from a loaded model does not match
                # the accuracy of the last epoch when the model was trained originally.
                # Training accuracy differs slightly during training epochs,
                # compared if you were to test again on the same training dataset,
                # after all the training is completed.
                #model_history = MODEL.evaluate(train_ds, return_dict=True)
                #print("\nTRAINING ACCURACY OVERALL (LOADED WEIGHTS): {:.4f}\n".format(model_history["accuracy"]))

            else:
                # Train the model on the training dataset.
                # This happens in all the tests.
                model_history = MODEL.fit(
                    train_ds,
                    epochs=EPOCHS
                    # shuffle=True  # We already shuffle when loading the dataset
                )
                model_history_dict = model_history.history

                #print("Training model history keys:", model_history.history.keys())

                print("\nTRAINING ACCURACY OVERALL:", model_history_dict["accuracy"][-1])

            if SAVE_MODELS:
                save_models_path_full = str(SAVE_MODELS_PATH) + '/' + model_file_name
                print("\nSaving model weights for subset '{}' to: {}".format(
                    test["subset"],
                    save_models_path_full
                    )
                )
                MODEL.save_weights(save_models_path_full)

        else:
            # If not training, we will re-use the model
            # from previous test (loop iteration).
            pass


        print("\nTesting the model on test data...\n")

        model_history = MODEL.evaluate(
            test_ds,
            return_dict=True
        )

        print("\nTESTING ACCURACY OVERALL: {:.4f}\n".format(model_history["accuracy"]))


        # --------------------------------------------------------------------
        # Print class names and accuracy

        # Map class integer to correct website name
        class_names = test_ds.class_names
        int_to_label = {idx: label for idx, label in enumerate(class_names)}

        #print("DEBUG: int_to_label", int_to_label)

        print("Calculating accuracy per class...")

        # Loop over Test Dataset and predict values.
        # We will use the prediction and ground truth to compute
        # the Confusion Matrix.
        y_true = []
        y_pred = []
        for images, labels in test_ds:
            preds = MODEL.predict(images, verbose=0)
            y_true.append(labels)
            y_pred.append(np.argmax(preds, axis=-1))
        y_true = np.concatenate(y_true)
        y_pred = np.concatenate(y_pred)

        # Compute confusion matrix
        cm = tf.math.confusion_matrix(y_true, y_pred, num_classes=NUM_OF_CLASSES).numpy()

        print("\nHere is the Confusion Matrix for reference:\n")
        print(cm)

        print("\nAnd the Confusion Matrix row/column websites are:")
        print(int_to_label)


        # --------------------------------------------------------------------
        # Compute statistics: TPR, FPR

        true_positives = tf.linalg.tensor_diag_part(cm)
        false_positives = tf.reduce_sum(cm, axis=0) - true_positives
        false_negatives = tf.reduce_sum(cm, axis=1) - true_positives

        total_samples = tf.reduce_sum(cm)

        # TN = Total - (TP + FP + FN)
        true_negatives = total_samples - (true_positives + false_positives + false_negatives)

        # Calculate TPR = TP / (TP + FN)
        tpr_per_class = tf.math.divide_no_nan(true_positives, true_positives + false_negatives)
        print("\nOne vs Rest TPR per class:")
        for i, stat in enumerate(tpr_per_class.numpy()):
            class_name = int_to_label[i]
            print(f"Class '{class_name}' has TPR: {stat:.4f}")
            if class_name not in RESULTS_TPR:
                RESULTS_TPR[class_name] = []
            RESULTS_TPR[class_name].append(stat)


        # Calculate FPR = FP / (FP + TN)
        fpr_per_class = tf.math.divide_no_nan(false_positives, false_positives + true_negatives)
        print("\nOne vs Rest FPR per class:")
        for i, stat in enumerate(fpr_per_class.numpy()):
            class_name = int_to_label[i]
            print(f"Class '{class_name}' has FPR: {stat:.4f}")
            if class_name not in RESULTS_FPR:
                RESULTS_FPR[class_name] = []
            RESULTS_FPR[class_name].append(stat)


        # ----------------------------------------------------------------
        # Save Confusion Matrix chart as numbers and percentages

        def save_confusion_matrix(cm, TYPE, FONT_SIZE, IMG_OUTPUT_DIR):

            # We can save a Confusion Matrix with numbers or percentages in each cell
            val_format = ""
            if TYPE == "percentage":
                # Convert numbers to percentage.
                # We do this by dividing the entry number by
                # the sum of the Matrix row/column.
                totals = cm.sum(axis=1, keepdims=True)
                cm_data = np.divide(cm * 100.0, totals, out=np.zeros_like(cm, dtype=float), where=totals != 0)
                val_format = ".1f"
            elif TYPE == "numbers":
                val_format = "d"
                # The Matrix already contains numbers, so we do not need to convert anything.
                cm_data = cm
            else:
                exit("Error: unknown CM type")

            disp = ConfusionMatrixDisplay(confusion_matrix=cm_data, display_labels=class_names)
            fig, ax = plt.subplots(figsize=(10, 10))
            disp.plot(cmap=plt.cm.Blues, values_format=val_format, ax=ax)
            plt.title('CNN Confusion Matrix for subset {} ({})'.format(test["subset"], TYPE))
            plt.xticks(rotation=90)

            # Change font size of the inner matrix numbers
            for text in disp.text_.ravel():
                text.set_fontsize(FONT_SIZE)

            # Font size for the axis labels
            ax.set_xlabel('Predicted website', fontsize=FONT_SIZE)
            ax.set_ylabel('True website', fontsize=FONT_SIZE)

            # Font size for the tick marks (websites)
            ax.tick_params(axis='both', which='major', labelsize=FONT_SIZE)

            # Prevent labels from being cut
            plt.tight_layout()

            plt.savefig("{}/{}-confusion-matrix-{}.png".format(
                IMG_OUTPUT_DIR, test["subset"], TYPE)
            )
            plt.close()

        print("\nSaving confusion matrix plots...")
        save_confusion_matrix(cm, "percentage", FONT_SIZE, IMG_OUTPUT_DIR)
        save_confusion_matrix(cm, "numbers", FONT_SIZE, IMG_OUTPUT_DIR)


    # --------------------------------------------------------------------
    # Plot graphs of OvR TPR and FPR for all dates


    print("\nSaving accuracy graphs...")

    save_accuracy_graphs(RESULTS_TPR, SUBSETS, IMG_OUTPUT_DIR, FONT_SIZE, "tpr")
    save_accuracy_graphs(RESULTS_FPR, SUBSETS, IMG_OUTPUT_DIR, FONT_SIZE, "fpr")

    print("")
    print("-" * 50)
    print("")
    print("Summary of subsets (dates):", SUBSETS)
    print("")

    print("\nSummary of {} for all subsets (dates) (rates):".format("TPR"))
    for res in RESULTS_TPR:
        #print(res, [float(x) for x in np.round(RESULTS_TPR[res], 4)])  # 4 decimal places
        print(res, [f"{x:.4g}" for x in RESULTS_TPR[res]])  # 4 sig fig

    print("\nSummary of {} for all subsets (dates) (rates):".format("FPR"))
    for res in RESULTS_FPR:
        print(res, [f"{x:.4g}" for x in RESULTS_FPR[res]])  # 4 sig fig


    now_datetime = datetime.now()
    print("\nFinished script at:", now_datetime)
    print("Total time:", now_datetime - start_datetime)


if __name__ == "__main__":
    main()
