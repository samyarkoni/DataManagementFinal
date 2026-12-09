# Run from Kanishk\ziphousing in PowerShell:  .\run_analysis.ps1
# Runs every analysis in order. All scripts read their data from Data/project.db (view modeling_table).
# Outputs (CSVs and PNGs) land in the outputs\ folder.
python -m pip install --quiet -r ..\..\requirements.txt

python src/eda_outcomes.py                       # outcome distributions, heatmap, data quality
python src/plot_zoning_eda.py resilience         # zoning plots vs outcome 1
python src/plot_zoning_eda.py real_chg_2022_23   # zoning plots vs outcome 2
python src/plot_timeseries.py                    # price paths, most vs least resilient (reads zhvi_monthly)
python src/analysis_ols.py                       # OLS with metro fixed effects, VIF, Spearman, HHI quartiles
python src/model_linear.py                       # Ridge and Lasso
python src/check_leakage.py                      # does within-metro demeaning leak? (compares R2)
python src/model_tree.py --all                   # Random Forest and Gradient Boosting, ~3 minutes
Write-Host "Done. See the outputs folder."
