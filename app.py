#dashboard del progetto MRP
#avvio dal terminale, nella cartella del progetto: streamlit run app.py
import io
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from mrp.loader import carica_dati
from mrp.motore import esegui_mrp
from mrp.scenari import confronta_scenari
from mrp.tabelle import (
    calcola_indicatori,
    tabella_anagrafica,
    tabella_articoli,
    tabella_distinta,
    tabella_ordini,
    tabella_record,
)

PERCORSO_JSON = Path(__file__).parent / "data" / "prodotto.json"
CARTELLA_ASSETS = Path(__file__).parent / "assets"

#scenari selezionabili: nome mostrato -> regola forzata -> None = regole archivio
COLORE_PRINCIPALE = "#E0A800"
COLORI_SCENARI = ["#555555", "#E0A800", "#B0B0B0"]
SCENARI_DASHBOARD = {
    "Base (regole da archivio)": None,
    "Tutto L4L": "L4L",
    "Tutto POQ": "POQ",
}


#funzioni di supporto
#legge Json una sola volta, successivamente Streamlit riutilizza il risultato
@st.cache_data
def carica_modello() -> dict:
    return carica_dati(PERCORSO_JSON)


#esegue MRP per lo scenario scelto -> risultato memorizzato per ogni scenario
@st.cache_data
def calcola_mrp(regola_forzata: str | None) -> dict:
    return esegui_mrp(carica_modello(), regola_forzata)


#tabella di confronto tra i tre scenari
@st.cache_data
def calcola_confronto() -> pd.DataFrame:
    return confronta_scenari(carica_modello())


#righe ordini da sollecitare evidenziate di rosso
def evidenzia_solleciti(riga: pd.Series) -> list[str]:
    if riga["Da sollecitare"]:
        return ["background-color: rgba(220, 53, 69, 0.25)"] * len(riga)
    return [""] * len(riga)


#converte una tabella in un file Excel tenuto in memoria
def in_excel(tabella: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    tabella.to_excel(buffer, index=False)
    return buffer.getvalue()


@st.dialog("Dettaglio indicatore", width="large")
def mostra_dettaglio(titolo: str, tabella: pd.DataFrame, evidenzia: bool = False) -> None:
    st.subheader(titolo)
    st.caption(f"{len(tabella)} righe")
    if evidenzia:
        st.dataframe(tabella.style.apply(evidenzia_solleciti, axis=1), hide_index=True)
    else:
        st.dataframe(tabella, hide_index=True)


#impostazioni della pagina e barra laterale
st.set_page_config(page_title="MRP - Project Work 27", page_icon="📦", layout="wide")
banner = CARTELLA_ASSETS / "banner.html"

if banner.exists():
    st.html(banner)
st.title("Pianificazione dei fabbisogni di materiale (MRP)")
st.caption("Project Work 27 - Distinta base, esplosione MRP e piano degli approvvigionamenti")

modello = carica_modello()
anagrafica = modello["anagrafica"]
orizzonte = modello["orizzonte"]

st.sidebar.header("Impostazioni")
nome_scenario = st.sidebar.radio("Scenario di calcolo", list(SCENARI_DASHBOARD.keys()))
regola_forzata = SCENARI_DASHBOARD[nome_scenario]
st.sidebar.write(f"**Prodotto finito:** {modello['prodotto_finito']}")
st.sidebar.write(f"**Orizzonte:** {orizzonte} settimane")
st.sidebar.write(f"**Articoli:** {len(anagrafica)}")

risultato = calcola_mrp(regola_forzata)
ordini = tabella_ordini(risultato["ordini"])
indicatori = calcola_indicatori(risultato)
articoli = tabella_articoli(risultato, anagrafica)


#indicatori di sintesi
st.subheader(f"Indicatori di sintesi - {nome_scenario}")
colonna1, colonna2, colonna3, colonna4 = st.columns(4)
colonna1.metric("Ordini pianificati", indicatori["N. Ordini"], border=True)
colonna2.metric("Da sollecitare", indicatori["Ordini da sollecitare"], border=True)
colonna3.metric("Quantità totale ordinata", indicatori["Quantità totale ordinata"], border=True)
colonna4.metric("Scorta media", indicatori["Scorta Media"], border=True)

if colonna1.button("📋 Vedi elenco", key="dettagli_ordini", width="stretch"):
    mostra_dettaglio("Tutti gli ordini pianificati", ordini, evidenzia=True)

if colonna2.button("📋 Vedi elenco", key="dettaglio_solleciti", width="stretch"):
    solleciti = ordini[ordini["Da sollecitare"]]
    mostra_dettaglio("Ordini da sollecitare", solleciti, evidenzia=True)

if colonna3.button("📋 Vedi elenco", key="dettaglio_quantita", width="stretch"):
    con_ordini = articoli[articoli["N. Ordini"] > 0]
    con_ordini = con_ordini.sort_values("Quantità Ordinata", ascending=False)
    mostra_dettaglio(
        "Quantità ordinata per articolo",
        con_ordini[["Codice", "Descrizione", "Provenienza", "N. Ordini", "Quantità Ordinata"]],
    )

if colonna4.button("📋 Vedi elenco", key="dettaglio_scorte", width="stretch"):
    scorte = articoli.sort_values("Scorta Media", ascending=False)
    mostra_dettaglio(
        "Scorta media per articolo",
        scorte[["Codice", "Descrizione", "Regola", "Scorta Media"]],
    )


#schede
scheda_bom, scheda_archivio, scheda_record, scheda_ordini, scheda_scenari = st.tabs([
    "🧩 Distinta base",
    "📋 Archivio articoli",
    "📈 Record MRP",
    "🚚 Piano ordini",
    "⚖️ Confronto scenari",
])


#distinta base
with scheda_bom:
    st.write("Legami padre -> figlio con coefficiente d'impiego.")
    st.dataframe(tabella_distinta(modello), hide_index=True)


#archivio articoli
with scheda_archivio:
    provenienza = st.radio("Mostra", ["tutti", "produzione", "acquisto"], horizontal=True)
    archivio = tabella_anagrafica(anagrafica)
    if provenienza != "tutti":
        archivio = archivio[archivio["Provenienza"] == provenienza]
    st.write(f"{len(archivio)} articoli")
    st.dataframe(archivio, hide_index=True)


#record MRP di un articolo
with scheda_record:
    codici = list(risultato["record"].keys())
    codice = st.selectbox(
        "Articolo",
        codici,
        format_func=lambda c: f"{c} - {anagrafica[c]['descrizione']}",
    )
    record = risultato["record"][codice]
    articolo = anagrafica[codice]

    info1, info2, info3, info4, info5 = st.columns(5)
    info1.metric("Livello", record["livello"])
    info2.metric("Provenienza", articolo["provenienza"])
    info3.metric("Regola", record["regola"])
    info4.metric("Lead time", f"{articolo['lead_time']} sett.")
    info5.metric("Scorta di sicurezza", articolo["scorta_sicurezza"])

    st.dataframe(tabella_record(record))


    #grafico della disponibilità prevista con la linea della scorta di sicurezza
    dati_grafico = pd.DataFrame({
        "Settimana": list(range(1, orizzonte + 1)),
        "Disponibile previsto": record["disponibile_previsto"],
    })
    grafico = px.line(
        dati_grafico,
        x="Settimana",
        y="Disponibile previsto",
        markers=True,
        title=f"Disponibilità prevista di {codice}",
        color_discrete_sequence=[COLORE_PRINCIPALE],
    )
    grafico.update_traces(fill="tozeroy")
    grafico.add_hline(
        y=articolo["scorta_sicurezza"],
        line_dash="dash",
        line_color="red",
        annotation_text="Scorta di sicurezza",
    )
    st.plotly_chart(grafico)


    st.write("**Ordini pianificati per questo articolo**")
    ordini_articolo = ordini[ordini["Codice"] == codice]
    if len(ordini_articolo) == 0:
        st.info("Nessun ordine nelle settimane dell'orizzonte: la giacenza è sufficiente.")
    else:
        st.dataframe(ordini_articolo.style.apply(evidenzia_solleciti, axis=1), hide_index=True)


#piano ordini
with scheda_ordini:
    filtro1, filtro2 = st.columns(2)
    solo_solleciti = filtro1.checkbox("Mostra solo gli ordini da sollecitare")
    tipo = filtro2.selectbox("Provenienza", ["tutte", "produzione", "acquisto"])

    ordini_filtrati = ordini
    if solo_solleciti:
        ordini_filtrati = ordini_filtrati[ordini_filtrati["Da sollecitare"]]
    if tipo != "tutte":
        ordini_filtrati = ordini_filtrati[ordini_filtrati["Provenienza"] == tipo]

    st.write(f"{len(ordini_filtrati)} ordini - in rosso quelli da sollecitare")
    st.dataframe(ordini_filtrati.style.apply(evidenzia_solleciti, axis=1), hide_index=True)


    #esportazione del piano ordini filtrato a video in Excel e Csv
    download1, download2 = st.columns(2)
    download1.download_button(
        "Scarica in CSV",
        data=ordini_filtrati.to_csv(index=False, sep=";").encode("utf-8-sig"),
        file_name="piano_ordini.csv",
        mime="text/csv",
    )
    download2.download_button(
        "Scarica in Excel",
        data=in_excel(ordini_filtrati),
        file_name="piano_ordini.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


#confronto scenari
with scheda_scenari:
    confronto = calcola_confronto()
    st.dataframe(confronto, hide_index=True)

    grafico1, grafico2 = st.columns(2)
    barre_ordini = px.bar(
        confronto,
        x="Scenario",
        y="N. Ordini",
        title="Numero di ordini",
        color="Scenario",
        color_discrete_sequence=COLORI_SCENARI,
    )
    barre_ordini.update_layout(showlegend=False)
    grafico1.plotly_chart(barre_ordini)

    barre_scorta = px.bar(
        confronto,
        x="Scenario",
        y="Scorta Media",
        title="Scorta Media",
        color="Scenario",
        color_discrete_sequence=COLORI_SCENARI,
    )
    barre_scorta.update_layout(showlegend=False)
    grafico2.plotly_chart(barre_scorta)


#guida scenari
with st.expander("ℹ️ Come leggere la dashboard"):
    st.write("""
        - Scegli lo **Scenario di calcolo** nella barra laterale.
        - Gli **indicatori** in alto riassumono il piano.
        - Nelle schede trovi: la **Distinta Base**, l'**Archivio Articoli**,
        il **Record MRP** di ogni MRP con il grafico delle disponibilità,
        il **Piano Ordini** (in rosso gli ordini da sollecitare) e il **Confronto** tra gli scenari.
    """)










