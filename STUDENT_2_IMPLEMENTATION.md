# Documentație – componenta Studentului 2

## Raport PDF
`module/exports/pdf_export.py` expune funcția `generate_pdf(report_data) -> bytes`.
PDF-ul include rezumat executiv, filtre, parametri și câte un capitol pentru
fiecare dintre cele patru analize. Tabelele, graficele și harta sunt desenate
vectorial, iar fontul Unicode este încorporat în PDF pentru diacritice.

## Hărți și agregare
`module/geographic/geographic_data.py` agregă câmpurile `county` și
`county_code` din dataset-ul deja filtrat. Această structură este reutilizată
în Excel și PDF. `module/geographic/maps.py` generează choropleth și cercuri
proporționale pentru pagina geografică.

## Sursa geografică
- Dataset principal cu 32.575 de înregistrări la momentul generării și cele două
  coloane geografice demonstrative.
- `data/credit_geography.csv`: agregare de verificare, 42 de rânduri județene.
- `data/romania_counties.geojson`: 42 de poligoane administrative reale.
- Localizarea înregistrărilor este sintetică, ponderată după populația rezidentă
  provizorie INS 2026. Nu este o localizare reală a clienților.
- Atribuire geometrii: geo-spatial.org / ANCPI / INS, mirror
  National-Youth-Foundation/harta-romania-uat, licență CC BY-SA 4.0.

Schema și metodologia sunt detaliate în `data/GEOGRAPHY_DATA.md`.


## Cartodiagrame în Excel

Foaia „05 Geografie” include două imagini PNG generate local cu Pillow:
- hartă de intensitate a ratei de neplată;
- hartă de intensitate a ponderii județului în totalul creditelor.

Imaginile sunt statice în workbook și sunt generate din agregările filtrate care
alimentează tabelul geografic. Pagina Streamlit păstrează suplimentar harta cu
cercuri proporționale cu numărul de credite.
