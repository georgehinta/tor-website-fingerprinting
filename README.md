# Tor website fingerprinting over time

We tested how long a CNN could recognize a website from its Tor traffic after the archived version of the page changed.

## Team credits

George, G N, Raman and Jimmy worked on this project together.

## About this copy

The first commit (`63c3030`) is the code exactly as the team submitted it, with personal info removed. The later commits rework that code for this public copy: they move the scripts into functions so they can be imported, fix bugs in output paths, evaluation labels and trace filtering, and add `smoke_test.py`. The team's own code comments are all kept. Where the reworked code no longer matches one of them, a line starting with `Reworked note:` sits under it. `merge-datasets.py` is unchanged from the submission. To see the original, browse the repo at the first commit or run `git diff 63c3030 HEAD`.

## How it works

Each visit becomes a sequence of packet directions. The preprocessor drops the timestamps and maps incoming traffic to `1` and outgoing traffic to `2`. Keras converts these tokens to integers and pads or truncates each sequence to the configured length. A one-dimensional CNN predicts one of the websites in the training set.

For the first date, the runner holds out 20% of the traces. For each later date it reuses the trained model and evaluates every trace in that subset. The confusion matrices show which sites the model confused. The per-site plots show how often it recognized a site and how often it assigned that label to another site.

## Run it

I checked the offline pipeline on Windows with Python 3.13.9 and TensorFlow 2.22.0. The course setup used Python 3.12 and TensorFlow 2.21.0.

```shell
gh repo clone georgehinta/tor-website-fingerprinting
cd tor-website-fingerprinting
python -m venv .venv
```

On Windows, clone into a short path such as `C:\src` to keep TensorFlow's installation paths short. Run these commands in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe smoke_test.py
```

On Linux or macOS, use the environment's Python directly.

```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python smoke_test.py
```

The smoke test makes 40 traces for two invented sites, preprocesses them, and trains for one epoch. It evaluates a second subset and checks that the runner wrote 10 plots. It then loads each submitted checkpoint and checks its output on two synthetic inputs. The temporary traces and plots disappear at the end. The printed accuracy is just for the fixture.

### With the project data

The PowerShell example below assumes you have the January 2024 experiment data. On Linux or macOS, use `.venv/bin/python` in place of the Windows interpreter path. The preprocessor expects one `packets.csv` per visit under `data/raw/<website>/<subset>/<trace>/`. Each CSV has a `Time,Direction` header and directions of `-1` or `1`. Make an empty output folder before running it.

```powershell
mkdir data/classes
.\.venv\Scripts\python.exe construct-class-directories.py --from-dataset-full data/raw --output data/classes
.\.venv\Scripts\python.exe cnn.py --dataset-preprocessed data/classes --output results/2024 --tests-json tests-2024.json --epochs 60 --vector-length 15000 --load-models model-weights
```

For August 2026, use the archive or direct-download test plan with 30 epochs and a vector length of 25000. Those arguments also select the checkpoint filename. To train fresh weights, replace `--load-models model-weights` with `--save-models results/weights`. Even when loading weights, the runner reads the training subset to reconstruct the token vocabulary and website label order.

## Data

We visited Wayback Machine copies of 15 websites through Tor using a dedicated collection setup. We recorded our own page loads, estimated how many Tor cells each TCP packet carried, and kept the direction of each cell. We checked packet-file and screenshot sizes to flag failed downloads. Some archived pages still loaded only partially.

The first experiment covers snapshots from January 1, 2024 through January 1, 2025. In August 2026 we compared archived and direct visits for eight of those sites. The submission supplied no trace dataset or download link. This repo contains the collector, the offline tools, size thresholds, and model weights. `collect-url-tor-packets.py` is the team's collector, unchanged from the submission. It is Linux only and runs as root: it starts `tcpdump` on every interface while Chromium loads each page through Tor (SOCKS proxy on 127.0.0.1:9050), so close anything else that uses the network before running it. It also needs `scapy`, the `tor` service and `chromium-browser`, which are not in `requirements.txt`. The smoke test does not use it.

## Results

For January 1, 2024, the team paper reports **88% training accuracy and 86.5% held-out accuracy** across the 15 websites (section 4.2.1). These are same-date results. When we tested later snapshots, the change in recognition rate depended on the website.

The August experiment showed how much the source of the training data mattered. Wikipedia kept the same recall when we trained on archive visits and switched the test set to direct visits. Brave went from 97% to zero. Each percentage below is the share of that site's visits the model labeled correctly (team paper, Table 2).

| Website | Archive training, archive test | Archive training, direct test |
| --- | ---: | ---: |
| Apple | 76% | 33% |
| Bilibili | 90% | 92% |
| Brave | 97% | 0% |
| GitHub | 93% | 65% |
| Google | 91% | 74% |
| Netflix | 85% | 78% |
| Wikipedia | 100% | 100% |
| YouTube | 99% | 0% |

The model always chooses from the websites in its training set. We did not measure performance on visits to arbitrary websites.

## Repo layout

| Path | Use |
| --- | --- |
| `cnn.py` | Train or load the CNN, evaluate each subset, and write the plots |
| `construct-class-directories.py` | Convert raw trace CSVs into one text file per visit, grouped by subset and website |
| `collect-url-tor-packets.py` | Visit each site through Tor and record the packets and a screenshot (Linux, root) |
| `remove-failed-traces.py` | Check packet files and screenshots against the size rules and prompt before removing failed visits |
| `merge-datasets.py` | Move a second batch of visits into an existing raw dataset |
| `tests-*.json` | Experiment plans specifying the training and test subsets |
| `website-conditions-*.json` | Download quality thresholds by site and subset |
| `model-weights/` | The January checkpoint and both August checkpoints |
| `smoke_test.py` | Generate temporary synthetic traces and check the offline pipeline |
| `requirements.txt` | Python dependencies |

## Notes

Team project for CMPT 479 (AI in Security), SFU, Summer 2026. We used TensorFlow/Keras for the model, pandas for the CSVs, and NumPy, scikit-learn and Matplotlib for evaluation. The paper and its setup PDF are omitted from this copy. This repository has no license.
