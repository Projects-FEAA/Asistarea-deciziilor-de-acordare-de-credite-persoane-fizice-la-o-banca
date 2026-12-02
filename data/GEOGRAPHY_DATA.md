# Sursa geografică pentru Tema 2

Dataset-ul principal `credit_risk_dataset_final_proiect.csv` nu conține județ,
localitate sau cod poștal. Aplicația nu atribuie județe clienților în mod artificial.

Pentru activarea hărților sunt necesare:

## data/credit_geography.csv

Un rând pentru fiecare județ, cu următoarele coloane:
- `county_code`: cod unic care corespunde cu `properties.code` din GeoJSON.
- `county_name`: numele județului.
- `loan_count`: numărul de credite.
- `bad_payers`: numărul de rău-platnici; nu poate depăși loan_count.
- `total_volume`: volumul total creditat.
- `latitude`, `longitude`: coordonatele punctului reprezentativ al județului.
- `source`: sursa documentată a indicatorilor.
- `period`: perioada de referință.

Rata de neplată este calculată de aplicație ca `bad_payers / loan_count`.

## data/romania_counties.geojson

GeoJSON FeatureCollection cu un feature pentru fiecare județ. Proprietatea
`properties.code` trebuie să corespundă codului din CSV.

## Validitate și interpretare

1. Nu completați lipsa locației prin alocare aleatorie.
2. Nu prezentați date demonstrative ca date reale.
3. Documentați sursa, perioada, unitatea și metoda de agregare.
4. Numitorul ratei de neplată este totalul creditelor din județ.
5. În această versiune, agregatele geografice sunt o sursă independentă și nu sunt
   filtrate după vârsta, venitul sau tipul de credit din panoul raportului. Raportul
   afișează explicit această limitare.
6. Fără o sursă validă, aplicația afișează o explicație, iar PDF-ul consemnează că
   secțiunea geografică nu este disponibilă. Cerința de hartă nu este astfel
   demonstrată complet.

Nu adăugați fișiere fictive în repository doar pentru a activa harta.
