# Run from Kanishk\ziphousing in PowerShell:  .\run_analysis.ps1
# Runs every analysis in order. Outputs (CSVs and PNGs) land in the outputs\ folder.
python -m pip install --quiet pandas numpy scikit-learn scipy statsmodels matplotlib

python src/eda_outcomes.py                       # outcome distributions, heatmap, data quality
python src/plot_zoning_eda.py resilience         # zoning plots vs outcome 1
python src/plot_zoning_eda.py real_chg_2022_23   # zoning plots vs outcome 2
python src/analysis_ols.py                       # OLS with metro fixed effects, VIF, Spearman, HHI quartiles
python src/model_linear.py                       # Ridge and Lasso
python src/model_tree.py --all                   # Random Forest and Gradient Boosting, ~3 minutes
Write-Host "Done. See the outputs folder."
