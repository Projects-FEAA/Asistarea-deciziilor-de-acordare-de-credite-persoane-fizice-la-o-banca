# Documentație – componenta Studentului 2

## Raport PDF
`module/exports/pdf_export.py` expune funcția `generate_pdf(report_data) -> bytes`.
Funcția consumă tabelele, seriile, filtrele și parametrii produși de
`build_report_data()`; nu duplică logica statistică.

Raportul include rezumat executiv, filtre, parametri, concluzii descriptive și capitole
pentru pondere, risc de neplată, evoluția volumului, impactul dobânzilor și geografie.
Tabelele și graficele sunt randate în PDF. Secțiunea geografică devine hartă numai dacă
sursa trece validarea.

## Hărți
`module/geographic/geographic_data.py` validează CSV-ul agregat și GeoJSON-ul.
`module/geographic/maps.py` generează choropleth și cercuri proporționale în aplicație.
Pagina `pages/5_Distributie_Geografica.py` afișează hărțile și tabelul sursă.

Schema sursei este descrisă în `data/GEOGRAPHY_DATA.md`.

## Limitare cunoscută
CSV-ul principal nu conține câmp geografic. Acest PR implementează suportul tehnic și
comportamentul corect în lipsa datelor, dar nu poate demonstra o cartodiagramă cu rezultate
geografice reale până la furnizarea unei surse valide și documentate.
