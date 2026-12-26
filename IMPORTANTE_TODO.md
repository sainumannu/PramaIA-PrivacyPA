# IMPORTANTE — cose da fare: PrivacyManager

**Aggiornato:** 26 dicembre 2026 · **Per:** il team di PrivacyManager

Questo file elenca quello che il team di PrivacyManager deve ancora fare per rispettare le regole comuni della piattaforma PramaIA. Le regole, con il perché e gli esempi, sono in [`PramaIA-AppTemplate/IMPORTANTE_TODO.md`](../PramaIA-AppTemplate/IMPORTANTE_TODO.md): i numeri tra parentesi rimandano lì. Quando un punto è fatto, segnatelo qui.

## Da fare

- [ ] **Note di versione** (regola 19). Pubblicare `GET /changelog.json` (di solito il file `frontend/public/changelog.json`) nel formato `pramaia-changelog/1`, con le note della versione attuale scritte per l'utente, in italiano e in inglese. A ogni rilascio aggiungere in cima la nuova versione, con lo stesso numero riportato da `/api/health`. Dal Portal 1.2.0 le novità compaiono all'accesso a chi usa l'app, e nello storico del pulsante **Novità**. Formato e regole: [`PramaIA-Portal/NOTE_DI_VERSIONE.md`](../PramaIA-Portal/NOTE_DI_VERSIONE.md). Verifica: `http://<app>/changelog.json` risponde con il JSON, non con la pagina dell'interfaccia.
- [ ] **Indirizzo del Portal dal registro** (regola 20). Al 22/12/2026 il `.env` installato ha `PORTAL_URL=http://localhost:3080`, con anche la porta sbagliata (il Portal è sulla 8091): sui PC degli utenti «Esci» e «Vai al Portal» non portano al Portal. Nell'installer: leggere `HKLM\SOFTWARE\PramaIA\Portal` (valori `Url` e `Port`, vista a 64 bit) e scrivere `PORTAL_URL` = `Url` e `PORTAL_API_URL` = `http://localhost:<Port>`; se la chiave manca, chiedere l'indirizzo come campo obbligatorio e rifiutare localhost; in aggiornamento correggere un `PORTAL_URL` su localhost. Funzioni pronte nella `installer_lib.iss` del template. Verifica: da un altro PC, «Esci» porta al Portal. Correggere anche il fallback `http://localhost:3080` in `frontend/src/services/runtimeConfig.ts`.
- [ ] **Catalogo per il Copilot** (regole 4 e 5). Esporre `GET /api/copilot/catalog` e `GET /api/copilot/operations/{id}` secondo il contratto [`COPILOT_API.md`](../PramaIA-SysAdmin2/docs/COPILOT_API.md), con `risk`, `confirm` e `sensitive` corretti, `x-copilot.classification` per operazione e `x-personal: true` sui campi con dati personali.
- [ ] **Permessi controllati sul server** (regola 3). Prima che l'app venga abilitata nel Copilot, verificare che:
   - ogni pagina o sezione riservata a un ruolo abbia i propri endpoint protetti con lo stesso ruolo;
   - le scritture di configurazione richiedano il ruolo di configurazione o di amministratore;
   - le liste filtrino i record per utente sul server, non nell'interfaccia;
   - un'operazione non permessa risponda 403, con un test per un utente normale (403) e per un amministratore (200).
- [ ] **Nuovo installer** (regola 7). Le correzioni già fatte (sotto) arrivano alle installazioni solo con un nuovo installer: alzare la versione, metterlo nella cartella `installer_output` letta dal pacchetto Platform, e dopo l'installazione svuotare o archiviare in un posto riservato i log vecchi, che contengono ancora i token (verifica: `findstr /S /C:"token=eyJ" *.log` non trova nulla).
- [ ] **Collegamento al Portal su richiesta dell'app** (regola 13). Se nel `.env` manca `APP_CLIENT_SECRET`, l'app deve chiedere da sola al Portal di essere collegata (`POST /api/public/app-link/requests`) e aspettare l'approvazione, invece di cercare una licenza locale e finire in sola lettura senza spiegare perché. All'admin dell'app va mostrato il motivo (in attesa di approvazione, non registrata, rifiutata), con «Richiedi di nuovo». Implementazione di riferimento: HelpDesk 2.0.11, `backend/services/portal_link.py`. Senza questo, se l'app è installata su un server diverso dal Portal non riceve la licenza finché qualcuno non copia il secret a mano.
- [ ] **Verifica della licenza** (regola 15). Copiare le correzioni dal template (commit `b6eee3c`), tutte insieme, con i relativi test. Restano da sistemare:
  - Date senza ora (`"2030-12-31"`) o senza fuso: oggi il confronto con l'ora UTC dà errore e la verifica non riesce mai. Una scadenza vale fino alla fine del giorno, un'emissione dal suo inizio, senza fuso si intende UTC (`_parse_validity_date`, `_validate_dates`).
  - Stesse regole per la copia locale `license_cache.json`, usata quando il Portal non risponde (`_load_local_or_fail` in `portal_license_client.py`).
  - `max_version` è un massimo: `"999.x"`, che il Portal usa per «qualunque versione», oggi viene rifiutato; anche `"*"` deve valere sempre (`_version_tuple`, `_validate_version`).
  - `LicenseService.APP_VERSION` è fisso a `"1.0.0"`: deve dare la versione installata (nel template `backend/version.py`, che legge `version.txt` scritto da `build-release.ps1` e installato da `installer.iss`).
  - Un file di licenza locale con firma errata, o senza firma, deve dare `SIGNATURE_INVALID` e non `LICENSE_MISSING`, con e senza Portal configurato (`LicenseSignatureError`, `_signature_invalid`).
  - Verifica: nel log di avvio compare `✅ License valid`.
- [ ] **Log e assistenza** (regola 21, decisione del 26/12/2026). Servono:
  - un log di installazione per ogni installazione o aggiornamento (`logs\install-*.log`);
  - il codice della richiesta nei messaggi di errore e in ogni riga del log;
  - in Impostazioni → Assistenza, come ultima scheda: dettaglio di debug a tempo senza riavvio e pacchetto per l'assistenza;
  - la copia facoltativa al syslog, che non blocca mai l'app.

  Copiare dal template, così come sono, i file elencati nella regola. Poi adattare `main.py`, `run_service.py` (o il file
  d'avvio generato da `build-release.ps1`, se l'app ne ha uno), `portal_jwt.py`, `copilot/policy.py`, `apiClient.ts`,
  `SettingsPage.tsx` e l'installer, come descritto lì. Verifica dopo l'installazione:
  - `logs\install-*.log` contiene `[CONTROLLO] Servizio avviato`;
  - il log dell'app inizia con le righe `Avvio |`;
  - il pacchetto si scarica da Impostazioni → Assistenza e non contiene segreti.
- [ ] **Stessa struttura delle altre app** (regola 22, decisione del 26/12/2026).
  - Intestazione con gli stessi pulsanti nello stesso ordine e nessun pulsante proprio.
  - Pagine comuni su `/`, `/settings` e `/guides`.
  - Schede delle Impostazioni in quest'ordine: Utenti, Organigramma, Permessi, Configurazione, Licenza, Backup, Branding,
    Assistenza. Le impostazioni proprie dell'app vanno in Configurazione.

  Confrontare con un'app generata dal template e riportare le differenze. I componenti comuni modificati si propongono
  nel template o si tolgono.

## Già fatto

- [x] **Token nel frammento** (regola 10), 25/12/2026: il frontend legge `#token=` (`takeTokenFromUrl()` in `frontend/src/services/authGuard.ts`, test in `authGuard.test.ts`) e accetta ancora `?token=`; `GET /api/health` dichiara `"token_in_fragment": true`, quindi il Portal apre l'app con `#token=` dalla prima versione installata che lo contiene.
- [x] Controllo di `aud` (regola 1): c'era già.
- [x] Nessun token nei log (regola 2): `redact_query()` nel middleware, `access_log=False`, test: commit `c3256eb`.

## Riferimenti

- [`PramaIA-AppTemplate/IMPORTANTE_TODO.md`](../PramaIA-AppTemplate/IMPORTANTE_TODO.md): le regole condivise tra le app
- [`PramaIA-Copilot/docs/SEGNALAZIONE_PERMESSI_E_TOKEN.md`](../PramaIA-Copilot/docs/SEGNALAZIONE_PERMESSI_E_TOKEN.md): segnalazione su permessi e token nei log
- [`PramaIA-SysAdmin2/docs/COPILOT_API.md`](../PramaIA-SysAdmin2/docs/COPILOT_API.md): contratto del catalogo `pramaia-copilot/1`
