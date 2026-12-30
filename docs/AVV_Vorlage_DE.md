# Vereinbarung zur Auftragsverarbeitung (AVV) – Vorlage

> **Vorlage, keine Rechtsberatung.** Vor dem ersten zahlenden Kunden einmal prüfen lassen
> (z. B. kostenlose Gründungsberatung der WKO). Felder in [eckigen Klammern] ausfüllen.

**zwischen**

[Name des Unternehmens], [Adresse], [FN / UID falls vorhanden]
– im Folgenden „Verantwortlicher“ –

**und**

[Ihr Name / Ihre Firma], [Adresse], [GISA-Zahl / UID]
– im Folgenden „Auftragsverarbeiter“ –

## 1. Gegenstand und Dauer

1.1 Der Auftragsverarbeiter erstellt für den Verantwortlichen monatliche Datenanalysen und Berichte
(„dataFast“) auf Basis der vom Verantwortlichen bereitgestellten Verkaufsdaten.

1.2 Die Vereinbarung gilt für die Dauer des Hauptvertrags (Abonnement) und endet automatisch mit diesem.

## 2. Art und Zweck der Verarbeitung

| Punkt | Inhalt |
|---|---|
| Zweck | Monatliche Auswertung von Umsätzen, Bestellungen, Produkten und Kanälen; Erstellung und Versand eines Berichts |
| Art | Abrufen bzw. Hochladen, Bereinigen, Pseudonymisieren, Auswerten, Berichtserstellung, Löschen |
| Datenarten | Bestelldatum, Bestellnummer, Betrag, Menge, Produkt, Kategorie, Verkaufskanal, Kundenkennung |
| Betroffene | Kund:innen des Verantwortlichen |
| Nicht verarbeitet | Adressen, Telefonnummern, Zahlungsdaten, besondere Kategorien (Art. 9 DSGVO) |

## 3. Technische und organisatorische Maßnahmen (Art. 32 DSGVO)

- **Datenminimierung:** Beim Import werden nur die oben genannten Felder übernommen; alle anderen Spalten werden verworfen.
- **Pseudonymisierung:** Namen und E-Mail-Adressen von Kund:innen werden beim Import durch einen Einweg-Code ersetzt (SHA-256 mit geheimem Schlüssel).
- **Keine Speicherung:** Rohdaten werden nur für die Dauer der Berichtserstellung im Arbeitsspeicher gehalten und danach verworfen. Fertige Berichte werden höchstens [30] Tage aufbewahrt.
- **Zugriff nur lesend:** Verbindungen zu Shop, Kasse oder Datenbank erfolgen ausschließlich mit Lese-Rechten; der Verantwortliche kann den Zugang jederzeit widerrufen.
- **Verschlüsselung:** Übertragung nur über TLS (HTTPS / verschlüsselter E-Mail-Versand). Zugangsschlüssel werden ausschließlich als verschlüsselte Secrets gespeichert.
- **KI-Auswertung (falls aktiviert):** An den KI-Dienst werden nur monatliche Summen übermittelt, keine Einzelbestellungen und keine Kundenkennungen.

## 4. Unterauftragsverarbeiter

Der Verantwortliche stimmt folgenden Unterauftragsverarbeitern zu:

| Dienst | Zweck | Ort |
|---|---|---|
| [Streamlit Community Cloud / Snowflake Inc.] | Betrieb der Anwendung | [USA – EU-US Data Privacy Framework prüfen] |
| [GitHub Inc.] | Automatischer Monatslauf | [USA – EU-US Data Privacy Framework prüfen] |
| [Google (Gmail)] | E-Mail-Versand des Berichts | [EU/USA] |
| [Anthropic PBC] (nur wenn KI aktiv) | Formulierung von Empfehlungen aus Monatssummen | [USA] |

Neue Unterauftragsverarbeiter werden mindestens [14] Tage vorher per E-Mail angekündigt; der
Verantwortliche kann widersprechen und den Vertrag in diesem Fall kündigen.

## 5. Pflichten des Auftragsverarbeiters

- Verarbeitung nur auf dokumentierte Weisung des Verantwortlichen.
- Vertraulichkeit aller Personen, die Zugang zu den Daten haben.
- Unterstützung bei Anfragen betroffener Personen (Auskunft, Löschung).
- Meldung einer Datenschutzverletzung ohne unangemessene Verzögerung, spätestens binnen [48] Stunden.
- Nachweis der Einhaltung dieser Vereinbarung auf Anfrage.

## 6. Löschung und Rückgabe

Nach Vertragsende werden alle Daten und Berichte binnen [30] Tagen gelöscht, sofern keine
gesetzliche Aufbewahrungspflicht besteht. Die Löschung wird auf Wunsch schriftlich bestätigt.

## 7. Schlussbestimmungen

Es gilt österreichisches Recht. Änderungen bedürfen der Schriftform (E-Mail genügt).

&nbsp;

[Ort], am [Datum]

_____________________________ &nbsp;&nbsp;&nbsp;&nbsp; _____________________________
Verantwortlicher &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Auftragsverarbeiter
