# Open University Learning Analytics Dataset (OULAD)

## Official Sources & Attribution
- **Official OULAD Website:** https://research.stem.open.ac.uk/ouanalyse/dataset/
- **UCI Machine Learning Repository:** https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset
- **Citation:** Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). *Open University Learning Analytics dataset*. Scientific Data, 4, 170171.

## Acquisition Instructions
Run the helper script from the repository root:
```powershell
.\.venv\Scripts\python.exe ml\scripts\download_oulad.py
```
If automatic downloading is blocked on your network, download the dataset archive manually from either official URL above and extract `studentInfo.csv`, `studentAssessment.csv`, `assessments.csv`, `studentVle.csv`, and `studentRegistration.csv` into this `ml/data/oulad/` directory. Raw `.csv` and `.zip` files are excluded from Git via `.gitignore`.

