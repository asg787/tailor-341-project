from pathlib import Path
import re
import statistics

eval_dir = Path(__file__).resolve().parent

files = sorted(eval_dir.glob("index_results*.txt"))

configurations = [
    "Baseline",
    "ASIN-first composite",
    "Date-first composite",
    "Partial covering index"
]

results = {name: [] for name in configurations}

for file in files:
    content = file.read_text()

    times = re.findall(
        r"Execution Time:\s+([\d.]+)\s+ms",
        content
    )

    if len(times) != 4:
        print(f"Skipping {file.name}: incomplete results")
        continue

    for name, time in zip(configurations, times):
        results[name].append(float(time))

if not results["Baseline"]:
    raise SystemExit("No complete experiment results found.")

baseline = statistics.median(results["Baseline"])

print("\nINDEX PERFORMANCE SUMMARY")
print("-" * 85)

print(
    f"{'Configuration':<26}"
    f"{'Runs':>6}"
    f"{'Mean (ms)':>12}"
    f"{'Median (ms)':>14}"
    f"{'Speedup':>12}"
    f"{'Reduction':>13}"
)

print("-" * 85)

for name, times in results.items():
    mean = statistics.mean(times)
    median = statistics.median(times)
    speedup = baseline / median
    reduction = (1 - median / baseline) * 100

    print(
        f"{name:<26}"
        f"{len(times):>6}"
        f"{mean:>12.3f}"
        f"{median:>14.3f}"
        f"{speedup:>11.2f}x"
        f"{reduction:>12.2f}%"
    )

print("-" * 85)