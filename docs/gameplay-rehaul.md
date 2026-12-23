# Proposta: rehaul del gameplay

Hai ragione, e il problema è nel gioco, non solo nel bot. Prima la diagnosi con le prove, poi i principi, poi le
proposte concrete, poi come le dividerei in milestone.

---

## 1. Diagnosi

Ho ripreso la prima partita dei racconti (Usish, "riporta il cucciolo alla madre") e ho seguito nel codice cosa è
successo davvero.

**Le "ukyer towers" decisive.** Il passo "trova qualcosa di nutriente" si è chiuso da solo al passo 244: il bot era
passato sotto quegli alberi, ne aveva raccolto i semi per mangiare, e `check_pack` ha visto che erano nutrienti. Nessuno
ha deciso di usarli per la missione: il gioco ha segnato "fatto" perché nello zaino c'era una cosa con la proprietà
giusta. Anche "trova dove dorme la bestia" si è chiuso da solo, al passo 5996, passando per caso sulle sue tracce.
**Metà della missione si è risolta senza una scelta.**

**Le prove con la stellina.** La sfida finale l'ha tentata più volte: "Try it anyway" a +4 di difficoltà, fallita;
poi è tornata giorni dopo e l'ha vinta. Il gioco permette di tentare senza avere i requisiti, e un fallimento costa
poco: si riprova altrove o più tardi. La strategia migliore è tentare tutto, sempre. Quando la strategia migliore è
"tenta tutto", nessuna scelta conta.

**Il giro a caso.** In parte è il bot: sceglie mosse a caso dal 15 al 30% delle volte. Ma un giocatore vero non
farebbe molto meglio, perché il gioco non gli dà le informazioni per pianificare:
- non sa dov'è quello che gli serve (la mappa è vuota finché non la cammina);
- non sa quanto costa andarci (i tempi sono stime);
- non sa cosa troverà (il loot è un'estrazione da un pool del posto);
- non sa cosa lo fermerà per strada (gli eventi sono tiri a caso a ogni ora).

**Il loot.** Ogni posto raggiunto una volta al giorno apre un *find* di 3 cose tirate dal posto, con la rarità
spostata dal grado del tiro. Quello che hai fatto (cacciato, cercato, parlato) cambia poco quello che ottieni.

**I SOLVE.** Ogni SOLVE è d20 + 2·stat + bonus contro 16. Il giocatore può scegliere la stat, ma non può prepararsi,
spendere qualcosa per migliorare le probabilità, o scegliere un compromesso. Anche "sicuro" non è sicuro. È una slot
machine con una manopola.

---

## 2. Cosa dice la teoria

Sid Meier: *un gioco è una serie di scelte interessanti*. Una scelta è interessante quando ha quattro cose:

1. **Un compromesso**: nessuna opzione è sempre la migliore. Qui "tenta tutto" domina, quindi il compromesso non c'è.
2. **Informazione sufficiente**: puoi prevedere le conseguenze, almeno in parte. Qui non vedi la mappa, non vedi i
   costi, non vedi i requisiti veri.
3. **Conseguenze che contano**: la scelta cambia cosa succede dopo. Qui il loot non dipende dalla scelta e i passi si
   chiudono da soli.
4. **Una tua espressione**: con l'abilità vinci più spesso. Qui un bot a caso e uno attento vincono quasi uguale.

Il caso non è il problema. Il problema è **dove** sta. Giochi come Slay the Spire, Into the Breach, FTL, Blades in
the Dark e Disco Elysium tengono il caso **prima** della scelta (cosa trovi, cosa ti capita) e lasciano la scelta
informata. Qui il caso è **dopo**: scegli quasi alla cieca e poi tiri.

Quattro idee da rubare:
- **Slay the Spire, FTL**: la mappa si vede tutta dall'inizio, con il tipo di ogni nodo. La strategia è scegliere il
  percorso.
- **Into the Breach**: il nemico annuncia cosa farà. Il gioco è risolvere un problema visibile.
- **Blades in the Dark**: un tiro ha una *posizione* (controllata, rischiosa, disperata) e un *effetto* (limitato,
  normale, grande). Ti prepari per migliorare la posizione. Puoi pagare un prezzo per alzare l'effetto. Un fallimento
  porta una complicazione, non un muro.
- **Disco Elysium**: le prove hanno requisiti chiari. Alcune si possono ritentare solo dopo che è cambiato qualcosa
  (hai imparato, hai un oggetto), non semplicemente riprovando.

C'è anche una misura semplice per sapere se le scelte contano: **due bot**, uno che sceglie a caso e uno che
pianifica. Se vincono uguale, le scelte non contano. L'obiettivo: il bot che pianifica vince almeno tre volte tanto.

E il titolo del gioco è già la risposta: **Read the Sign**. Il verbo centrale dovrebbe essere *leggere*: osservare,
chiedere, decifrare. Leggere bene deve darti un vantaggio concreto e misurabile.

---

## 3. Le proposte

### A. La mappa nota dall'orbita, i luoghi da scoprire

La nave ha scansionato il pianeta, quindi è sensato che il terreno si sappia già: rilievi, coste, fiumi, biomi,
ghiacci. Si vedono anche le luci delle città, se di notte ce ne sono (livello elettricità o più).
**Non si sa** chi ci vive, cosa cresce e cosa si muove lì; villaggi, rovine e pietre restano punti di domanda.
- I villaggi di livello basso sono `?` con un indizio ("fumo", "campi"), le rovine `?` senza nome.
- Le piante e le bestie di un bioma si sanno solo vedendole o facendosele dire.
- Il "perdersi" resta, ma solo dove ha senso (foresta fitta, nebbia, notte) e ti sposta di poco.

Così la mossa diventa una **destinazione scelta sulla mappa** con un percorso, non "cammina da quella parte".

### B. Il viaggio come piano, con costi e rischi visibili

Per ogni destinazione il gioco calcola **2-3 percorsi alternativi**:
- il più veloce;
- il più sicuro;
- uno che passa da un villaggio.

Per ognuno mostra ore, cibo che consumerai, dove puoi riposare e i rischi lungo la strada. I rischi si vedono sulla
mappa man mano che li conosci: un passo frequentato da banditi, il territorio di un predatore, un guado.

Gli eventi diventano **pochi e annunciati**. Non sono più un tiro a ogni ora: nascono dai rischi del percorso che hai
scelto. Ognuno è una scelta con un prezzo chiaro (perdi tempo, perdi merce, rischi la pelle), non un "tira per non
perdere".

Il cibo diventa una **risorsa da pianificare**: sai quanti giorni ti bastano, compri razioni nei villaggi, scegli un
percorso che passa da dove si mangia.

### C. Le missioni come un piano visibile, con requisiti veri

Chi ti dà la missione ti dice cosa serve, almeno a grandi linee: "Per riportare il cucciolo devi sapere dove dorme la
madre, e serve qualcosa che la calmi". Il piano del diario lo mostra dall'inizio, con i punti di domanda dove non sai.

- **Requisiti duri.** Una via si tenta solo quando hai tutto. "Try it anyway" sparisce dalle vie principali, oppure
  resta come scelta disperata con un costo serio ed esplicito.
- **I materiali si consegnano, non si hanno per caso.** Nessun passo si chiude da solo. Quando hai qualcosa che
  potrebbe andare, scegli tu di usarlo: "Usa i semi di ukyer per calmare la madre". Il gioco ti dice quanto va bene:
  la qualità del materiale dà il bonus. E lo sai solo se lo conosci: esaminato, provato o spiegato da qualcuno.
- **Dove trovarlo.** Il passo dice dove si trova una cosa così: "cresce nelle paludi", "la vendono i Keelush". Grazie
  alla mappa nota (A) puoi pianificare il viaggio per andarla a prendere. È questo che dà **intento** a una mossa.
- **Ritentare.** Una via fallita non si ritenta subito. Si riapre solo se cambia qualcosa: un oggetto migliore, un
  indizio, la fiducia di qualcuno.

### D. I SOLVE come decisioni: preparazione, posizione, effetto

Il tiro resta (è un roguelite), ma diventa leggibile e influenzabile:
- **Il numero esatto.** Si vede cosa serve: "ti serve 9 o più sul d20". Se sei sicuro, è sicuro.
- **Prepararsi.** Prima di tentare puoi spendere qualcosa per migliorare la posizione: ore (osservare, aspettare
  l'ora giusta), un oggetto consumato, la fiducia di qualcuno, un indizio. Ogni preparazione dice quanto aggiunge.
- **Posizione ed effetto**, come in Blades in the Dark:
  - una posizione **disperata** fa male se fallisci, una **controllata** no;
  - l'**effetto** dice quanto ottieni: un successo limitato fa avanzare il passo a metà.
- **Fallire in avanti.** Un fallimento non chiude solo la via: porta una complicazione che cambia la situazione e
  apre un'altra strada. Per esempio i cacciatori ti cacciano, ma uno di loro ti segue per parlarti di notte.
- **Il patto col diavolo.** Su un tiro che è venuto male puoi pagare un prezzo scelto (salute, soldi, fiducia) per
  trasformarlo in un successo parziale.

### E. Loot che viene da quello che hai fatto

Il *find* generico in ogni posto sparisce. Ottieni quello che la tua azione può dare, e il grado dice **quanto** e
**quanto buono**:

| Azione | Cosa dà |
|---|---|
| Cacciare una bestia | le sue parti: carne, pelle, osso |
| Raccogliere una pianta | quella pianta |
| Cercare in una rovina | il rottame delle stanze che hai raggiunto |
| Parlare | quello che la persona sa |
| Commerciare | quello che il villaggio produce |
| Aiutare qualcuno | quello che ha, e la sua fiducia |

Ogni cosa che prendi dice a cosa serve nel tuo piano. Il raro viene da scelte rischiose: la stanza più profonda, la
bestia più grande, la persona più difficile da convincere. Non viene dalla distanza dal lander.

### F. Leggere i segni come verbo centrale

È il cuore del titolo. Osservare, chiedere, leggere tracce, cartelli e incisioni deve darti informazioni **precise e
usabili**:
- dove dorme la bestia;
- cosa vuole davvero l'anziano;
- quale delle tre piante è velenosa;
- quale percorso è sorvegliato.

Ogni informazione così si traduce in un vantaggio concreto: un requisito soddisfatto, una preparazione, un rischio
evitato. Il gioco premia chi legge prima di agire.

### G. I tre cicli di ricompensa

- **Il momento**: ogni mossa ha un perché (vado lì perché c'è quella cosa), ogni azione dà la cosa che l'azione può
  dare.
- **La partita**: il piano della missione si riempie, ogni passo fatto rende visibilmente più facile il successivo
  (meno difficoltà, una scorciatoia, un alleato).
- **Tra le partite**: titoli, potenziamenti della nave e la memoria dei pianeti restano come sono.

---

## 4. Cosa resta e cosa cambia

Le missioni e il mondo restano come sono: cause, persone, ecologia, storia, scadenze, cose da portare, scelte.
Cambia il modo di giocarli:

| Oggi | Dopo |
|---|---|
| mappa vuota, si scopre camminando | terreno noto dall'orbita, luoghi e vita da scoprire |
| "cammina da quella parte" | destinazione sulla mappa, 2-3 percorsi con i costi |
| eventi a caso a ogni ora | pochi rischi annunciati dal percorso scelto |
| passi materiali chiusi da soli | consegna scelta, con qualità e bonus |
| "Try it anyway" sempre | requisiti duri, ritentare solo se cambia qualcosa |
| d20 nudo | numero esatto, preparazione, posizione/effetto, patto |
| find a caso in ogni posto | loot dall'azione, grado = quantità e qualità |
| informazioni vaghe | indizi precisi che diventano vantaggi |

---

## 5. Milestone proposte

Ogni pezzo dietro un feature flag, così il gioco di oggi resta giocabile finché il nuovo non è pronto.

- **M36 La mappa e il viaggio** (A, B): terreno noto dall'orbita, luoghi `?`, destinazione scelta sulla mappa,
  percorsi alternativi con costi, eventi annunciati dal percorso, cibo da pianificare.
- **M37 Requisiti e preparazione** (C, D): piano della missione visibile dall'inizio, requisiti duri, consegna dei
  materiali, numero esatto, preparazioni, posizione ed effetto, fallire in avanti, patto col diavolo.
- **M38 Loot che ha senso** (E): loot dall'azione, il grado come quantità e qualità, il raro dal rischio.
- **M39 Leggere i segni** (F): indizi precisi da osservare, chiedere e leggere, ognuno legato a un vantaggio.

Con ognuna faccio un **bot che pianifica davvero**: va dove gli serve, si prepara, legge prima di tentare. Lo
confronto con il bot a caso su partite nuove. Se pianificare non vince almeno tre volte tanto, la milestone non è
finita.

Se ti va, comincio da M36 e M37 insieme: sono quelle che danno intento alle mosse e senso ai SOLVE.
