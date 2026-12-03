#!/usr/bin/env bash

set -u

TRACK="${1:?usage: ./run_boxplots.sh <track> [solver]   e.g. ./run_boxplots.sh main_2024}"
SOLVER="${2:-cadical}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
CSV="${PROJECT_DIR}/data/cnfstats/${TRACK}/combined.csv"
OUT="${PROJECT_DIR}/results/plots/${TRACK}"

if [ ! -f "${CSV}" ]; then
    echo "error: ${CSV} not found (run main.py for track ${TRACK} first)"
    exit 1
fi

STATS=(
    cs_variables
    cs_clauses
    cs_clause_variable_ratio
    cs_lines
    cs_bytes
    cs_literals
    cs_maximum_literal_occurrence
    cs_maximum_variable_occurrence
    cs_smallest_size
    cs_smallest_size_count
    cs_median_size
    cs_average_size
    cs_sum_of_size_squares
    cs_largest_size
    cs_largest_size_count
)

failed=""

if [ -z "${PYTHON:-}" ]; then
    if command -v python >/dev/null 2>&1; then PYTHON=python; else PYTHON=python3; fi
fi

echo "python:  $(command -v "${PYTHON}")"
echo "plot.py: ${SCRIPT_DIR}/plot.py"
echo "input:   ${CSV}"
echo "output:  ${OUT}/cnfstats"

if [ "$("${PYTHON}" -c 'import pandas, matplotlib; print("ok")' 2>/dev/null | tr -d '\r')" != "ok" ]; then
    echo "error: '${PYTHON}' cannot import pandas and matplotlib (wrong interpreter?)."
    echo "       Start the script with the Python you use for plot.py, e.g.: PYTHON=python ./run_boxplots.sh ..."
    exit 1
fi

for stat in "${STATS[@]}"; do
    echo "== ${stat}"
    pdf="${OUT}/cnfstats/${stat}_boxplot_${SOLVER}.pdf"
    rm -f "${pdf}"
    if ! "${PYTHON}" "${SCRIPT_DIR}/plot.py" --csv "${CSV}" --o "${OUT}" --solver "${SOLVER}" --stat "${stat}" --box_only; then
        failed="${failed} ${stat}"
    elif [ ! -f "${pdf}" ]; then
        echo "   plot.py finished without error but did not write ${pdf}"
        failed="${failed} ${stat}"
    fi
done

echo
if [ -n "${failed}" ]; then
    echo "failed:${failed}"
    exit 1
fi
echo "done: ${#STATS[@]} boxplots in ${OUT}/cnfstats"