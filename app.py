import csv
import io
import math
import os
from pathlib import Path

from flask import Flask, render_template, request, send_file


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DATASET = DATA_DIR / "Ads_CTR_Optimisation.csv"

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024


def parse_csv(file_obj) -> tuple[list[str], list[list[int]]]:
    reader = csv.reader(file_obj)
    rows = [row for row in reader if row]
    if not rows:
        raise ValueError("CSV file is empty.")

    headers = [cell.strip() or f"Ad {index + 1}" for index, cell in enumerate(rows[0])]
    data_rows = []

    for row in rows[1:]:
        values = []
        for cell in row[: len(headers)]:
            try:
                values.append(int(float(cell)))
            except ValueError:
                values.append(0)

        if len(values) < len(headers):
            values.extend([0] * (len(headers) - len(values)))

        data_rows.append(values)

    if not data_rows:
        raise ValueError("CSV file must contain at least one data row.")

    return headers, data_rows


def run_ucb(columns: list[str], rows: list[list[int]]) -> dict:
    n_rounds = len(rows)
    n_ads = len(columns)

    ads_selected = []
    numbers_of_selections = [0] * n_ads
    sums_of_rewards = [0] * n_ads
    total_reward = 0

    for n in range(n_rounds):
        ad = 0
        max_upper_bound = 0

        for i in range(n_ads):
            if numbers_of_selections[i] > 0:
                average_reward = sums_of_rewards[i] / numbers_of_selections[i]
                delta_i = math.sqrt(3 / 2 * math.log(n + 1) / numbers_of_selections[i])
                upper_bound = average_reward + delta_i
            else:
                upper_bound = float("inf")

            if upper_bound > max_upper_bound:
                max_upper_bound = upper_bound
                ad = i

        ads_selected.append(ad)
        numbers_of_selections[ad] += 1
        reward = rows[n][ad]
        sums_of_rewards[ad] += reward
        total_reward += reward

    results = []
    for i, column in enumerate(columns):
        selections = numbers_of_selections[i]
        rewards = sums_of_rewards[i]
        ctr = rewards / selections if selections else 0
        results.append(
            {
                "ad": column,
                "index": i,
                "selections": selections,
                "rewards": rewards,
                "ctr": ctr,
            }
        )

    best = max(results, key=lambda item: item["selections"]) if results else None

    return {
        "results": results,
        "best": best,
        "total_reward": total_reward,
        "rounds": n_rounds,
        "ads": n_ads,
        "ads_selected": ads_selected,
    }


def load_dataset_from_request():
    uploaded = request.files.get("dataset")
    if uploaded and uploaded.filename:
        stream = io.StringIO(uploaded.stream.read().decode("utf-8-sig"))
        return parse_csv(stream), uploaded.filename

    if not DEFAULT_DATASET.exists():
        raise FileNotFoundError("Default dataset not found. Upload a CSV file to continue.")

    with DEFAULT_DATASET.open(newline="", encoding="utf-8-sig") as file_obj:
        return parse_csv(file_obj), DEFAULT_DATASET.name


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/analyze")
def analyze():
    try:
        (columns, rows), filename = load_dataset_from_request()
        summary = run_ucb(columns, rows)
    except Exception as exc:
        return render_template("index.html", error=str(exc)), 400

    return render_template("results.html", summary=summary, filename=filename)


@app.post("/download")
def download():
    selections = request.form.get("ads_selected", "")
    content = selections.replace(",", "\n")
    buffer = io.BytesIO(content.encode("utf-8"))
    return send_file(
        buffer,
        as_attachment=True,
        download_name="ads_selected.txt",
        mimetype="text/plain",
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
@app.route('/')
def home():
    return render_template('index.html')

@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":
        # Run UCB code here
        return render_template(
            "results.html",
            best_ad=best_ad,
            total_reward=total_reward,
            selection_counts=selection_counts
        )

    return render_template("index.html")