# Wellbore Stability Mud Window

PET E 520 (Energy Rock Engineering), Assignment 4. A Python/Streamlit app that calculates the safe drilling mud-weight window for a borehole, with and without mud-pressure diffusion.

- `engine.py`: all engineering calculations (Chapter 7 wall stresses with thermal effect, Mohr–Coulomb conditions A–F, tensile fracture, mud diffusion)
- `plots.py`: matplotlib figures
- `app.py`: Streamlit interface (inputs, field/SI units, results, plots, tables, CSV/PNG export, save/load session)

Run locally:

```
pip install -r requirements.txt
streamlit run app.py
```
