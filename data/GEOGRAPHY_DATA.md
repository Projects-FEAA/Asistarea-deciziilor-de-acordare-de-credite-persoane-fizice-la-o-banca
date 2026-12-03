# Date geografice – Tema 2 SAD

## Decizia de modelare

Județul este păstrat ca atribut în dataset-ul principal, în coloanele `county` și
`county_code`. Astfel, rapoartele nu combină două baze de date independente:
toate cele patru analize și agregarea geografică pornesc din aceleași înregistrări
filtrate. Studentul 1 păstrează stratul comun de date; generatorul Excel și PDF
primesc același obiect `report_data`.

## Important: localizarea este sintetică

Dataset-ul proiectului nu conținea o localizare geografică a clienților. Pentru
demonstrarea funcționalității de cartodiagramă, fiecărei înregistrări i-a fost
alocat determinist un județ, prin selecție pseudoaleatoare ponderată după populația
rezidentă provizorie la 1 ianuarie 2026. Repartizarea folosește seed-ul fix
`20261202` și ponderile INS, matricea POP105A, prezentate în statistici.ro.

Această metodă oferă o distribuție plauzibilă ca ordin de mărime între județe,
dar **nu reprezintă județul real de domiciliu al clientului**, distribuția reală
a portofoliului unei bănci sau o statistică oficială a creditelor pe județe.
Rata de neplată pe județ este calculată din înregistrările proiectului după
alocarea demonstrativă, deci trebuie prezentată ca rezultat sintetic.

## Fișiere

### `data/credit_risk_dataset_final_proiect.csv`

Dataset-ul de bază. Au fost adăugate:
- `county_code`: cod județean ISO 3166-2, de forma `RO-AB`;
- `county`: denumirea județului în limba română.

Înregistrările existente și valorile lor de credit nu au fost alterate de această
operațiune; au fost doar adăugate cele două coloane geografice sintetice.

### `data/credit_geography.csv`

Agregare de verificare pentru toate înregistrările din dataset, câte un rând pentru
fiecare dintre cele 42 de unități județene. Conține numărul de credite, numărul de
rău-platnici, rata de neplată, volumul și media creditelor, coordonatele reprezentative,
populația folosită ca pondere, metoda și marcajul `synthetic_demo`.

Acest fișier este un snapshot derivat din dataset-ul principal. **Nu este o a doua
sursă independentă pentru calculele raportului.** La generarea rapoartelor, aplicația
recalculează agregatele din subsetul filtrat, astfel încât Excel și PDF să respecte
aceleași filtre și parametri ca restul analizelor.

### `data/romania_counties.geojson`

Conține poligoanele reale ale celor 42 de unități județene, în coordonate WGS84.
Geometriile provin din mirror-ul National-Youth-Foundation/harta-romania-uat,
care indică drept sursă originală geo-spatial.org (date prelucrate pe baza ANCPI
și INS). A fost adăugat codul `properties.code` de forma `RO-AB`, folosit pentru
legătura cu dataset-ul, precum și coordonatele reprezentative ale județului.

**Atribuire obligatorie pentru geometrii:**
Date administrative © geo-spatial.org pe baza datelor ANCPI și INS; mirror
National-Youth-Foundation/harta-romania-uat. Licență CC BY-SA 4.0.

## Cum se calculează indicatorii

- `loan_count`: numărul de înregistrări din județ;
- `bad_payers`: suma valorilor `loan_status` (1 = rău-platnic);
- `default_rate`: `bad_payers / loan_count`;
- `total_volume`: suma `loan_amnt`;
- `credit_share`: `loan_count / totalul creditelor filtrate`.

În PDF și Excel, agregarea geografică se face din același `df_f` filtrat folosit
de `build_report_data()`. Pagina geografică are filtre standard proprii și
recalculează agregările pentru selecția curentă. Județele fără înregistrări în
selecția curentă sunt păstrate pe hartă cu zero credite și fără rată calculabilă.

## Surse și metodologie

- Limite administrative: geo-spatial.org / ANCPI / INS, mirror-ul
  [National-Youth-Foundation/harta-romania-uat](https://github.com/National-Youth-Foundation/harta-romania-uat)
  – CC BY-SA 4.0.
- Ponderi demografice: populația rezidentă provizorie la 1 ianuarie 2026,
  tabelul pe județe de pe [statistici.ro](https://statistici.ro/en/counties),
  care indică matricea INS POP105A ca sursă oficială.
- Seed pentru reproducerea alocării: `20261202`.

În prezentare, precizați explicit că localizarea și indicatorii geografici sunt
sintetici, iar formele județelor provin din limite administrative reale.


## Filtre și hărți native Excel

Pagina „Distribuția geografică” folosește aceleași filtre standard ca celelalte pagini
(vârstă, statutul locuinței, venit anual și tipul creditului). Agregările geografice
și cele trei vizualizări din aplicație sunt recalculate pentru subsetul filtrat.

În foaia Excel „05 Geografie” există două obiecte native Excel Map Chart:
1. rata de neplată pe județe;
2. ponderea județului în totalul creditelor filtrate.

Graficele folosesc tabelele auxiliare cu formule din foaia ascunsă _MapData, care
fac referire la tabelul vizibil din „05 Geografie”. Prin urmare, hărțile nu sunt imagini
PNG și se actualizează la recalcularea workbook-ului.

Cerințe de rulare: Microsoft Excel pentru Microsoft 365 instalat pe Windows,
pywin32 și conexiune la internet la generarea fișierului. Map Charts sunt create
prin Excel COM cu tipul xlRegionMap (140).
