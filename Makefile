PYTHON ?= .venv/Scripts/python.exe

.PHONY: all pull validate backtest bootstrap montecarlo xlsx dashboard memo compliance test lint clean distclean help

help:
	@echo "make all         Run the full pipeline (pull -> memo)"
	@echo "make pull        Pull BLS, GSA and USAspending data (~12 min first time)"
	@echo "make validate    Data quality report"
	@echo "make backtest    Settle the escalation convention against 17 bid years"
	@echo "make bootstrap   Block-bootstrap intervals for a bid placed today"
	@echo "make montecarlo  Variance decomposition, invariance test, price to win"
	@echo "make xlsx        The Excel pricing model"
	@echo "make dashboard   Browser dashboard and chart images"
	@echo "make memo        One-page memo PDF"
	@echo "make compliance  Cost volume compliance matrix"
	@echo "make test        Run the test suite"
	@echo "make clean       Delete generated reports (keeps the raw pull)"
	@echo "make distclean   Also delete the raw pull"

# Only refetches sources whose parquet is missing. Use FORCE=--force to refetch
# everything, or --only=eci,cpi to refresh one source.
pull:
	$(PYTHON) src/01_pull.py $(FORCE)

validate:
	$(PYTHON) src/02_validate.py

backtest:
	$(PYTHON) src/03b_backtest.py

bootstrap:
	$(PYTHON) src/03c_bootstrap.py

montecarlo:
	$(PYTHON) src/03d_montecarlo.py

xlsx:
	$(PYTHON) src/05_build_pricing_model_xlsx.py

dashboard:
	$(PYTHON) src/06_build_dashboard.py

memo:
	$(PYTHON) src/07_build_memo.py

compliance:
	$(PYTHON) src/08_build_compliance_matrix.py

# Order matters. The bootstrap and the Monte Carlo read the escalation history
# the backtest validates; the dashboard and the memo read every CSV above them;
# the memo embeds a chart image the dashboard step writes.
all: pull validate backtest bootstrap montecarlo xlsx dashboard memo compliance

test:
	$(PYTHON) -m pytest -q

clean:
	rm -f reports/backtest.csv reports/backtest_summary.md
	rm -f reports/bootstrap.csv reports/bootstrap_blocks.csv
	rm -f reports/variance_decomposition.csv reports/decomposition_prior_sensitivity.csv
	rm -f reports/invariance.csv reports/ptw_curve.csv
	rm -f reports/pricing_model.xlsx reports/compliance_matrix.xlsx
	rm -f reports/compliance_matrix.md reports/dashboard.html reports/memo.pdf
	rm -f reports/data_quality_report.md reports/data_quality_summary.csv
	rm -f docs/screenshots/*.png

distclean: clean
	rm -f data/raw/*.parquet reports/pull_manifest.csv
