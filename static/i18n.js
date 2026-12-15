// Preferenze (lingua, unità di misura, formati carta) e traduzione dell'interfaccia.
// Il testo di partenza è l'italiano: ogni stringa non presente nel dizionario resta in italiano.
const prefs = { lang: "it", units: "mm", paper: "eu", bleed: 0, bleed_mode: "existing", mark_color: "k", creep_kind: "light", creep_vals: null }; // bleed sempre in mm
const LANG_IDX = { en: 0, es: 1, pt: 2, de: 3 };
const T = {
  // barra superiore
  "+ Nuovo lavoro": ["+ New job", "+ Nuevo trabajo", "+ Novo trabalho", "+ Neuer Auftrag"],
  "Apri…": ["Open…", "Abrir…", "Abrir…", "Öffnen…"],
  "Salva": ["Save", "Guardar", "Salvar", "Speichern"],
  "Chiudi": ["Close", "Cerrar", "Fechar", "Schließen"],
  "Dati variabili": ["Variable data", "Datos variables", "Dados variáveis", "Variable Daten"],
  "Impose e pagine": ["Imposition & pages", "Imposición y páginas", "Imposição e páginas", "Ausschießen & Seiten"],
  "Cambia dati": ["Change data", "Cambiar datos", "Alterar dados", "Daten ändern"],
  "Immagini ZIP": ["Images ZIP", "Imágenes ZIP", "Imagens ZIP", "Bilder-ZIP"],
  "Modelli salvati": ["Saved templates", "Plantillas guardadas", "Modelos salvos", "Gespeicherte Vorlagen"],
  "Salva modello": ["Save template", "Guardar plantilla", "Salvar modelo", "Vorlage speichern"],
  "Genera PDF": ["Generate PDF", "Generar PDF", "Gerar PDF", "PDF erzeugen"],
  "Genera e imponi →": ["Generate & impose →", "Generar e imponer →", "Gerar e impor →", "Erzeugen & ausschießen →"],
  "Esporta": ["Export", "Exportar", "Exportar", "Exportieren"],
  "PDF normale": ["Standard PDF", "PDF normal", "PDF normal", "Normales PDF"],
  "PDF/VT (dati variabili)": ["PDF/VT (variable data)", "PDF/VT (datos variables)", "PDF/VT (dados variáveis)", "PDF/VT (variable Daten)"],
  "Profilo colore": ["Color profile", "Perfil de color", "Perfil de cor", "Farbprofil"],
  "Profilo colore PDF/VT": ["PDF/VT color profile", "Perfil de color PDF/VT", "Perfil de cor PDF/VT", "PDF/VT-Farbprofil"],
  "Aggiungi profilo (.icc)…": ["Add profile (.icc)…", "Añadir perfil (.icc)…", "Adicionar perfil (.icc)…", "Profil hinzufügen (.icc)…"],
  "Elimina profilo": ["Delete profile", "Eliminar perfil", "Excluir perfil", "Profil löschen"],
  "Automatico: profilo del PDF, altrimenti sRGB": ["Automatic: the profile of the PDF, otherwise sRGB", "Automático: perfil del PDF, si no sRGB", "Automático: perfil do PDF, senão sRGB", "Automatisch: Profil des PDFs, sonst sRGB"],
  "Un record (o un foglio, se è imposto) per ogni parte del documento. Struttura PDF/VT-1 compatibile, da verificare con il tuo preflight.": ["One record (or one sheet, if imposed) per document part. PDF/VT-1-compatible structure, to be checked with your preflight.", "Un registro (o una hoja, si está imposicionado) por cada parte del documento. Estructura compatible con PDF/VT-1, a verificar con tu preflight.", "Um registo (ou uma folha, se imposto) por cada parte do documento. Estrutura compatível com PDF/VT-1, a verificar com o seu preflight.", "Ein Datensatz (bzw. ein Bogen, falls ausgeschossen) pro Dokumentteil. PDF/VT-1-kompatible Struktur, mit Ihrem Preflight zu prüfen."],
  "Profilo aggiunto": ["Profile added","Perfil añadido","Perfil adicionado","Profil hinzugefügt"],
  "Dati da inserire in ogni parte": ["Data to include in each part","Datos a incluir en cada parte","Dados a incluir em cada parte","In jedem Teil enthaltene Daten"],
  "I dati di origine non sono più disponibili: genera di nuovo il PDF": ["The source data is no longer available: generate the PDF again","Los datos de origen ya no están disponibles: genera el PDF de nuevo","Os dados de origem já não estão disponíveis: gere o PDF novamente","Die Quelldaten sind nicht mehr verfügbar: PDF erneut erzeugen"],
  "Versione": ["Version","Versión","Versão","Version"],
  "Ruota di 180°": ["Rotate 180°", "Girar 180°", "Rodar 180°", "Um 180° drehen"],
  "Seleziona le pagine da ruotare": ["Select the pages to rotate", "Selecciona las páginas a girar", "Selecione as páginas a rodar", "Zu drehende Seiten auswählen"],
  "Scrivi le pagine da ruotare": ["Enter the pages to rotate", "Escribe las páginas a girar", "Escreva as páginas a rodar", "Zu drehende Seiten eingeben"],
  "Tutte": ["All", "Todas", "Todas", "Alle"],
  "Selezione": ["Selection", "Selección", "Seleção", "Auswahl"],
  "Pagine da ruotare": ["Pages to rotate", "Páginas a girar", "Páginas a rodar", "Zu drehende Seiten"],
  "Gradi": ["Degrees", "Grados", "Graus", "Grad"],
  "Inverti sequenza pagine": ["Reverse page sequence", "Invertir secuencia de páginas", "Inverter sequência de páginas", "Seitenfolge umkehren"],
  "Inverte la sequenza delle pagine": ["Reverses the page sequence", "Invierte la secuencia de páginas", "Inverte a sequência de páginas", "Kehrt die Seitenfolge um"],
  "Elimina le pagine": ["Delete the pages", "Elimina las páginas", "Exclui as páginas", "Seiten löschen"],
  "Duplica le pagine": ["Duplicate the pages", "Duplica las páginas", "Duplica as páginas", "Seiten duplizieren"],
  "Tiene solo le pagine indicate": ["Keeps only the pages given", "Conserva solo las páginas indicadas", "Mantém só as páginas indicadas", "Behält nur die angegebenen Seiten"],
  "Sposta le pagine prima della posizione indicata": ["Moves the pages before the given position", "Mueve las páginas antes de la posición indicada", "Move as páginas antes da posição indicada", "Verschiebt die Seiten vor die angegebene Position"],
  "Inserisce pagine bianche": ["Inserts blank pages", "Inserta páginas en blanco", "Insere páginas em branco", "Fügt leere Seiten ein"],
  "Ruota le pagine": ["Rotates the pages", "Gira las páginas", "Roda as páginas", "Dreht die Seiten"],
  "Dividi pagine…": ["Split pages…", "Dividir páginas…", "Dividir páginas…", "Seiten teilen…"],
  "Divide ogni pagina in due pagine": ["Splits each page into two pages", "Divide cada página en dos páginas", "Divide cada página em duas páginas", "Teilt jede Seite in zwei Seiten"],
  "Dividi pagine": ["Split pages", "Dividir páginas", "Dividir páginas", "Seiten teilen"],
  "Taglio": ["Cut", "Corte", "Corte", "Schnitt"],
  "Verticale: sinistra e destra": ["Vertical: left and right", "Vertical: izquierda y derecha", "Vertical: esquerda e direita", "Vertikal: links und rechts"],
  "Orizzontale: sopra e sotto": ["Horizontal: top and bottom", "Horizontal: arriba y abajo", "Horizontal: em cima e em baixo", "Horizontal: oben und unten"],
  "Margine da togliere": ["Margin to remove", "Margen a quitar", "Margem a retirar", "Zu entfernender Rand"],
  "Ogni pagina diventa due pagine, nell'ordine di lettura. Il risultato è un nuovo file, scelto subito per il lavoro.": ["Each page becomes two pages, in reading order. The result is a new file, chosen right away for the job.", "Cada página se convierte en dos, en orden de lectura. El resultado es un archivo nuevo, elegido de inmediato para el trabajo.", "Cada página passa a duas, na ordem de leitura. O resultado é um novo ficheiro, escolhido logo para o trabalho.", "Jede Seite wird zu zwei Seiten, in Lesereihenfolge. Das Ergebnis ist eine neue Datei, die sofort für den Auftrag gewählt wird."],
  "Dividi": ["Split", "Dividir", "Dividir", "Teilen"],
  "Rifila e sposta": ["Trim and shift", "Recortar y desplazar", "Aparar e deslocar", "Beschneiden und verschieben"],
  "Formato e scala": ["Size and scale", "Formato y escala", "Formato e escala", "Format und Skalierung"],
  "Scala": ["Scale", "Escala", "Escala", "Skalierung"],
  "Non scalare": ["Do not scale", "No escalar", "Não dimensionar", "Nicht skalieren"],
  "Percentuale": ["Percentage", "Porcentaje", "Percentagem", "Prozent"],
  "Adatta al formato": ["Fit to size", "Ajustar al formato", "Ajustar ao formato", "An Format anpassen"],
  "Riempi il formato (taglia)": ["Fill the size (crop)", "Rellenar el formato (recorta)", "Preencher o formato (corta)", "Format füllen (beschneiden)"],
  "Centra nel formato": ["Center in the size", "Centrar en el formato", "Centrar no formato", "Im Format zentrieren"],
  "Centra sul foglio (altrimenti in alto a sinistra)": ["Center on the sheet (otherwise top left)", "Centrar en la hoja (si no, arriba a la izquierda)", "Centrar na folha (senão, em cima à esquerda)", "Auf dem Bogen zentrieren (sonst oben links)"],
  "Scala (percentuale)": ["Scale (percentage)", "Escala (porcentaje)", "Escala (percentagem)", "Skalieren (Prozent)"],
  "Percentuale di scala": ["Scale percentage", "Porcentaje de escala", "Percentagem de escala", "Skalierungsprozent"],
  "Centra la pagina": ["Center the page", "Centrar la página", "Centrar a página", "Seite zentrieren"],
  "Rileggi le condizioni d'uso": ["Read the terms of use again", "Releer las condiciones de uso", "Reler as condições de uso", "Nutzungsbedingungen erneut lesen"],
  "Riduci lo zoom": ["Zoom out", "Reducir zoom", "Reduzir zoom", "Verkleinern"],
  "Aumenta lo zoom": ["Zoom in", "Aumentar zoom", "Aumentar zoom", "Vergrößern"],
  "Zoom in percentuale": ["Zoom in percent", "Zoom en porcentaje", "Zoom em percentagem", "Zoom in Prozent"],
  "Zoom: 100% = dimensione reale del foglio": ["Zoom: 100% = actual sheet size", "Zoom: 100% = tamaño real de la hoja", "Zoom: 100% = tamanho real da folha", "Zoom: 100 % = tatsächliche Bogengröße"],
  "Colonne": ["Columns", "Columnas", "Colunas", "Spalten"],
  "Righe": ["Rows", "Filas", "Linhas", "Zeilen"],
  "Esporta PDF": ["Export PDF", "Exportar PDF", "Exportar PDF", "PDF exportieren"],
  "Condizioni": ["Terms", "Condiciones", "Condições", "Bedingungen"],
  "Preferenze": ["Preferences", "Preferencias", "Preferências", "Einstellungen"],
  "Invita": ["Invite", "Invitar", "Convidar", "Einladen"],
  "Esci": ["Log out", "Salir", "Sair", "Abmelden"],
  "Apri un lavoro salvato (.vdp)": ["Open a saved job (.vdp)", "Abrir un trabajo guardado (.vdp)", "Abrir um trabalho salvo (.vdp)", "Gespeicherten Auftrag öffnen (.vdp)"],
  "Salva il lavoro (.vdp) per riaprirlo e modificarlo": ["Save the job (.vdp) to reopen and edit it", "Guarda el trabajo (.vdp) para reabrirlo y editarlo", "Salve o trabalho (.vdp) para reabri-lo e editá-lo", "Auftrag (.vdp) speichern, um ihn später zu öffnen und zu bearbeiten"],
  "Chiudi il lavoro e libera la memoria": ["Close the job and free memory", "Cerrar el trabajo y liberar memoria", "Fechar o trabalho e liberar memória", "Auftrag schließen und Speicher freigeben"],
  "Rileggi le condizioni d'uso": ["Read the terms of use again", "Releer las condiciones de uso", "Reler as condições de uso", "Nutzungsbedingungen erneut lesen"],
  // barra sopra il lavoro
  "Anteprima": ["Preview", "Vista previa", "Pré-visualização", "Vorschau"],
  "Abbondanza": ["Bleed", "Sangrado", "Sangria", "Beschnitt"],
  "Mostra o nascondi l'anteprima delle pagine": ["Show or hide the page preview", "Mostrar u ocultar la vista previa de las páginas", "Mostrar ou ocultar a pré-visualização das páginas", "Seitenvorschau ein- oder ausblenden"],
  "Mostra dov'è l'abbondanza e la pagina rispetto ai margini": ["Show where the bleed is and the page relative to the margins", "Muestra dónde está el sangrado y la página respecto a los márgenes", "Mostra onde está a sangria e a página em relação às margens", "Zeigt, wo der Beschnitt liegt und die Seite im Verhältnis zu den Rändern"],
  "Facciata": ["Side", "Cara", "Face", "Seite"],
  "foglio": ["sheet", "hoja", "folha", "Bogen"],
  "fronte": ["front", "frente", "frente", "vorne"],
  "retro": ["back", "dorso", "verso", "hinten"],
  "pagine": ["pages", "páginas", "páginas", "Seiten"],
  "Pagina rifilata": ["Trimmed page", "Página recortada", "Página refilada", "Beschnittene Seite"],
  "generata dal programma": ["generated by the program", "generado por el programa", "gerada pelo programa", "vom Programm erzeugt"],
  "già nel PDF": ["already in the PDF", "ya en el PDF", "já no PDF", "bereits im PDF"],
  "Nessuna abbondanza": ["No bleed", "Sin sangrado", "Sem sangria", "Kein Beschnitt"],
  "oltre il rifilo": ["beyond the trim", "más allá del corte", "além do refile", "über den Beschnitt hinaus"],
  "Segni di taglio spenti": ["Crop marks off", "Marcas de corte desactivadas", "Marcas de corte desligadas", "Schnittmarken aus"],
  "Aggiorno…": ["Updating…", "Actualizando…", "Atualizando…", "Aktualisiere…"],
  // monitor sul foglio
  "Monitor: abbondanza, margini e quote sul foglio": ["Monitor: bleed, margins and dimensions on the sheet", "Monitor: sangrado, márgenes y cotas en la hoja", "Monitor: sangria, margens e cotas na folha", "Monitor: Beschnitt, Ränder und Maße auf dem Bogen"],
  "Livelli del monitor": ["Monitor layers", "Capas del monitor", "Camadas do monitor", "Monitor-Ebenen"],
  "Rifilo": ["Trim", "Corte", "Refile", "Endformat"],
  "Margini e interspazio": ["Margins and gap", "Márgenes y espacio", "Margens e espaço", "Ränder und Abstand"],
  "Quote al passaggio del mouse": ["Dimensions on mouse over", "Cotas al pasar el ratón", "Cotas ao passar o mouse", "Maße beim Darüberfahren"],
  "Pagina": ["Page", "Página", "Página", "Seite"],
  "pagina vicina": ["adjacent page", "página contigua", "página vizinha", "Nachbarseite"],
  "Margini": ["Margins", "Márgenes", "Margens", "Ränder"],
  "nessuna": ["none", "ninguno", "nenhuma", "keiner"],
  "sx": ["left", "izq.", "esq.", "links"], "dx": ["right", "der.", "dir.", "rechts"],
  "alto": ["top", "arriba", "topo", "oben"], "basso": ["bottom", "abajo", "base", "unten"],
  "Prova": ["Test", "Prueba", "Teste", "Test"],
  "Crea un PDF di prova con pagine numerate": ["Create a test PDF with numbered pages", "Crear un PDF de prueba con páginas numeradas", "Criar um PDF de teste com páginas numeradas", "Test-PDF mit nummerierten Seiten erstellen"],
  "PDF di prova": ["Test PDF", "PDF de prueba", "PDF de teste", "Test-PDF"],
  "Crea": ["Create", "Crear", "Criar", "Erstellen"],
  "Pagine con il numero in grande e una cornice sul rifilo, per capire subito cosa fanno le impostazioni.": ["Pages with a big number and a frame on the trim, to see at a glance what the settings do.", "Páginas con el número grande y un marco en el corte, para ver al instante qué hacen los ajustes.", "Páginas com o número grande e uma moldura no refile, para ver de imediato o que fazem as configurações.", "Seiten mit großer Nummer und Rahmen am Endformat, um die Wirkung der Einstellungen sofort zu sehen."],
  "Assistente creep…": ["Creep assistant…", "Asistente de creep…", "Assistente de creep…", "Creep-Assistent…"],
  "Assistente creep": ["Creep assistant", "Asistente de creep", "Assistente de creep", "Creep-Assistent"],
  "Grammatura (g/m²)": ["Weight (g/m²)", "Gramaje (g/m²)", "Gramatura (g/m²)", "Flächengewicht (g/m²)"],
  "Volume della carta": ["Paper bulk", "Volumen del papel", "Volume do papel", "Papiervolumen"],
  "Spessore di un foglio": ["Thickness of one sheet", "Grosor de una hoja", "Espessura de uma folha", "Dicke eines Blattes"],
  "Lo spessore si calcola da grammatura × volume; puoi anche scriverlo a mano. Le pagine dei fogli interni si avvicinano al dorso di uno spessore per foglio piegato.": ["Thickness is weight × bulk; you can also type it. Pages of inner sheets move toward the spine by one thickness per folded sheet.", "El grosor se calcula con gramaje × volumen; también puedes escribirlo. Las páginas de las hojas interiores se acercan al lomo un grosor por hoja plegada.", "A espessura é gramatura × volume; também pode digitá-la. As páginas das folhas internas aproximam-se da lombada em uma espessura por folha dobrada.", "Die Dicke ergibt sich aus Gewicht × Volumen; sie kann auch eingegeben werden. Seiten innerer Bogen rücken pro gefalztem Bogen um eine Dicke zum Rücken."],
  "Applica": ["Apply", "Aplicar", "Aplicar", "Anwenden"],
  "Creep per foglio": ["Creep per sheet", "Creep por hoja", "Creep por folha", "Creep pro Bogen"],
  "fogli": ["sheets", "hojas", "folhas", "Bogen"],
  "scorrimento massimo": ["maximum shift", "desplazamiento máximo", "deslocamento máximo", "maximale Verschiebung"],
  "Fondi fronti/retri": ["Merge fronts/backs", "Fusionar frentes/dorsos", "Mesclar frentes/versos", "Vorder-/Rückseiten mischen"],
  "Le prime pagine sono i fronti, le ultime i retri: le alterna": ["The first pages are the fronts, the last ones the backs: interleaves them", "Las primeras páginas son los frentes y las últimas los dorsos: las alterna", "As primeiras páginas são as frentes e as últimas os versos: alterna-as", "Die ersten Seiten sind die Vorderseiten, die letzten die Rückseiten: sie werden abwechselnd gemischt"],
  "Fondi con il file scelto": ["Merge with the chosen file", "Fusionar con el archivo elegido", "Mesclar com o arquivo escolhido", "Mit gewählter Datei mischen"],
  "I fronti sono questo PDF, i retri il file scelto sopra": ["The fronts are this PDF, the backs the file chosen above", "Los frentes son este PDF y los dorsos el archivo elegido arriba", "As frentes são este PDF e os versos o arquivo escolhido acima", "Die Vorderseiten sind dieses PDF, die Rückseiten die oben gewählte Datei"],
  "retri al contrario": ["backs reversed", "dorsos al revés", "versos invertidos", "Rückseiten umgekehrt"],
  "Scegli il file dei retri nel menu sopra": ["Choose the backs file in the menu above", "Elige el archivo de los dorsos en el menú de arriba", "Escolha o arquivo dos versos no menu acima", "Datei der Rückseiten im Menü oben wählen"],
  "Monitor pagine…": ["Page monitor…", "Monitor de páginas…", "Monitor de páginas…", "Seitenmonitor…"],
  "Monitor pagine": ["Page monitor", "Monitor de páginas", "Monitor de páginas", "Seitenmonitor"],
  "Dimensioni, rifilo, abbondanza e rotazione di ogni pagina": ["Size, trim, bleed and rotation of every page", "Tamaño, corte, sangrado y rotación de cada página", "Tamanho, refile, sangria e rotação de cada página", "Größe, Beschnitt und Drehung jeder Seite"],
  "Strumenti sul file": ["File tools", "Herramientas del archivo", "Ferramentas do arquivo", "Dateiwerkzeuge"],
  "Dimensioni pagine…": ["Page sizes…", "Tamaños de página…", "Tamanhos de página…", "Seitengrößen…"],
  "Dimensioni pagine": ["Page sizes", "Tamaños de página", "Tamanhos de página", "Seitengrößen"],
  "Porta tutte le pagine allo stesso formato": ["Bring all pages to the same size", "Lleva todas las páginas al mismo tamaño", "Leve todas as páginas ao mesmo tamanho", "Alle Seiten auf dasselbe Format bringen"],
  "Annulla booklet…": ["Undo booklet…", "Deshacer folleto…", "Desfazer livreto…", "Broschüre auflösen…"],
  "Annulla booklet": ["Undo booklet", "Deshacer folleto", "Desfazer livreto", "Broschüre auflösen"],
  "Da un file già imposto torna alle pagine singole": ["From an already imposed file back to single pages", "De un archivo ya imposto a páginas sueltas", "De um arquivo já imposto para páginas simples", "Aus einer ausgeschossenen Datei zurück zu Einzelseiten"],
  "Dividi in file…": ["Split into files…", "Dividir en archivos…", "Dividir em arquivos…", "In Dateien teilen…"],
  "Dividi in file": ["Split into files", "Dividir en archivos", "Dividir em arquivos", "In Dateien teilen"],
  "Divide il PDF in più file": ["Splits the PDF into several files", "Divide el PDF en varios archivos", "Divide o PDF em vários arquivos", "Teilt das PDF in mehrere Dateien"],
  "Attenzione": ["Warning", "Atención", "Atenção", "Achtung"],
  "formati diversi": ["different sizes", "tamaños distintos", "tamanhos diferentes", "verschiedene Formate"],
  "Tutte le pagine hanno lo stesso formato": ["All pages have the same size", "Todas las páginas tienen el mismo tamaño", "Todas as páginas têm o mesmo tamanho", "Alle Seiten haben dasselbe Format"],
  "Pag.": ["Page", "Pág.", "Pág.", "Seite"],
  "Pagina intera": ["Full page", "Página completa", "Página inteira", "Ganze Seite"],
  "Abbondanza (sx · alto · dx · basso)": ["Bleed (left · top · right · bottom)", "Sangrado (izq. · arriba · der. · abajo)", "Sangria (esq. · topo · dir. · base)", "Beschnitt (links · oben · rechts · unten)"],
  "Box": ["Box", "Box", "Box", "Box"],
  "Rot.": ["Rot.", "Rot.", "Rot.", "Drehung"],
  "Mostrate le prime": ["Showing the first", "Se muestran las primeras", "Mostrando as primeiras", "Angezeigt werden die ersten"],
  "Come la prima pagina": ["Same as the first page", "Como la primera página", "Como a primeira página", "Wie die erste Seite"],
  "Come la pagina più grande": ["Same as the largest page", "Como la página más grande", "Como a maior página", "Wie die größte Seite"],
  "Metodo": ["Method", "Método", "Método", "Methode"],
  "Adatta (scala, nessun taglio)": ["Fit (scale, no cropping)", "Ajustar (escala, sin recorte)", "Ajustar (escala, sem corte)", "Einpassen (skalieren, kein Beschnitt)"],
  "Riempi (scala e taglia i bordi)": ["Fill (scale and crop the edges)", "Rellenar (escala y recorta los bordes)", "Preencher (escala e corta as bordas)", "Füllen (skalieren und Ränder beschneiden)"],
  "Centra senza scalare": ["Center without scaling", "Centrar sin escalar", "Centralizar sem escalar", "Zentrieren ohne Skalierung"],
  "Adatta": ["Fit", "Ajustar", "Ajustar", "Einpassen"], "Riempi": ["Fill", "Rellenar", "Preencher", "Füllen"], "Centra": ["Center", "Centrar", "Centralizar", "Zentrieren"],
  "Metodo di ridimensionamento": ["Resize method", "Método de redimensionado", "Método de redimensionamento", "Skalierungsmethode"],
  "Vale per tutte le pagine del lavoro: utile quando il PDF ha formati misti.": ["Applies to all pages of the job: useful when the PDF has mixed sizes.", "Vale para todas las páginas del trabajo: útil con PDF de tamaños mixtos.", "Vale para todas as páginas do trabalho: útil quando o PDF tem tamanhos mistos.", "Gilt für alle Seiten des Auftrags: nützlich bei gemischten Formaten."],
  "Rimuovi": ["Remove", "Quitar", "Remover", "Entfernen"],
  "Misure non valide": ["Invalid sizes", "Medidas no válidas", "Medidas inválidas", "Ungültige Maße"],
  "Schema": ["Scheme", "Esquema", "Esquema", "Schema"],
  "Riconosciuto": ["Recognized", "Reconocido", "Reconhecido", "Erkannt"],
  "Punto metallico": ["Saddle stitch", "Grapa", "Grampo", "Rückstichheftung"],
  "Brossura (segnature)": ["Perfect binding (signatures)", "Rústica (cuadernillos)", "Brochura (cadernos)", "Klebebindung (Lagen)"],
  "Facciate in ordine di lettura": ["Sides in reading order", "Caras en orden de lectura", "Faces em ordem de leitura", "Seiten in Lesereihenfolge"],
  "Pagine per segnatura": ["Pages per signature", "Páginas por cuadernillo", "Páginas por caderno", "Seiten pro Lage"],
  "Margine da togliere": ["Margin to remove", "Margen a quitar", "Margem a remover", "Zu entfernender Rand"],
  "Ogni facciata viene divisa a metà e le pagine tornano nell'ordine di lettura. Il margine serve se intorno alle facciate ci sono segni di taglio.": ["Each side is split in half and the pages return to reading order. Use the margin if there are crop marks around the sides.", "Cada cara se divide por la mitad y las páginas vuelven al orden de lectura. El margen sirve si hay marcas de corte alrededor.", "Cada face é dividida ao meio e as páginas voltam à ordem de leitura. A margem serve se houver marcas de corte ao redor.", "Jede Seite wird halbiert und die Seiten kommen in Lesereihenfolge zurück. Der Rand ist für Schnittmarken gedacht."],
  "Crea pagine singole": ["Create single pages", "Crear páginas sueltas", "Criar páginas simples", "Einzelseiten erstellen"],
  "punto metallico": ["saddle stitch", "grapa", "grampo", "Rückstichheftung"],
  "brossura": ["perfect binding", "rústica", "brochura", "Klebebindung"],
  "facciate in ordine di lettura": ["sides in reading order", "caras en orden de lectura", "faces em ordem de leitura", "Seiten in Lesereihenfolge"],
  "facciate": ["sides", "caras", "faces", "Seiten"],
  "affidabilità": ["reliability", "fiabilidad", "confiabilidade", "Zuverlässigkeit"],
  "alta": ["high", "alta", "alta", "hoch"], "bassa": ["low", "baja", "baixa", "niedrig"],
  "controlla il risultato": ["check the result", "revisa el resultado", "confira o resultado", "Ergebnis prüfen"],
  "Il file non sembra imposto: le pagine non sono facciate doppie. Puoi comunque scegliere uno schema.": ["The file does not look imposed: pages are not double sides. You can still choose a scheme.", "El archivo no parece imposto: las páginas no son caras dobles. Aun así puedes elegir un esquema.", "O arquivo não parece imposto: as páginas não são faces duplas. Você ainda pode escolher um esquema.", "Die Datei scheint nicht ausgeschossen: die Seiten sind keine Doppelseiten. Ein Schema kann trotzdem gewählt werden."],
  "Pagine singole create": ["Single pages created", "Páginas sueltas creadas", "Páginas simples criadas", "Einzelseiten erstellt"],
  "Ogni N pagine": ["Every N pages", "Cada N páginas", "Cada N páginas", "Alle N Seiten"],
  "oppure intervalli": ["or ranges", "o intervalos", "ou intervalos", "oder Bereiche"],
  "Ogni intervallo, separato da virgola, diventa un file. Con «ogni N» l'ultimo file può avere meno pagine.": ["Each comma-separated range becomes one file. With “every N” the last file may have fewer pages.", "Cada intervalo separado por comas se convierte en un archivo. Con «cada N» el último puede tener menos páginas.", "Cada intervalo separado por vírgula vira um arquivo. Com «a cada N» o último pode ter menos páginas.", "Jeder durch Komma getrennte Bereich wird eine Datei. Bei «alle N» kann die letzte weniger Seiten haben."],
  "Dividi e salva": ["Split and save", "Dividir y guardar", "Dividir e salvar", "Teilen und speichern"],
  "file salvati in": ["files saved in", "archivos guardados en", "arquivos salvos em", "Dateien gespeichert in"],
  "Unisci 2 pagine…": ["Join 2 pages…", "Unir 2 páginas…", "Unir 2 páginas…", "2 Seiten verbinden…"],
  "Unisci 2 pagine": ["Join 2 pages", "Unir 2 páginas", "Unir 2 páginas", "2 Seiten verbinden"],
  "Affianca le pagine a due a due su un'unica pagina": ["Places pages two by two on a single page", "Coloca las páginas de dos en dos en una sola página", "Coloca as páginas duas a duas numa única página", "Platziert Seiten paarweise auf einer Seite"],
  "Disposizione": ["Arrangement", "Disposición", "Disposição", "Anordnung"],
  "Affiancate (sinistra e destra)": ["Side by side (left and right)", "Una al lado de otra (izquierda y derecha)", "Lado a lado (esquerda e direita)", "Nebeneinander (links und rechts)"],
  "Una sopra l'altra": ["One above the other", "Una sobre otra", "Uma sobre a outra", "Übereinander"],
  "Crea pagine doppie da due pagine consecutive, senza segni né spazio. Imposta il layout; poi genera il PDF imposto.": ["Creates double pages from two consecutive pages, with no marks or gap. It sets the layout; then generate the imposed PDF.", "Crea páginas dobles con dos páginas consecutivas, sin marcas ni espacio. Ajusta el diseño; luego genera el PDF impuesto.", "Cria páginas duplas a partir de duas páginas consecutivas, sem marcas nem espaço. Ajusta o layout; depois gere o PDF imposto.", "Erzeugt Doppelseiten aus zwei aufeinanderfolgenden Seiten, ohne Marken und Abstand. Stellt das Layout ein; danach das ausgeschossene PDF erzeugen."],
  "Rotazione": ["Rotation", "Rotación", "Rotação", "Drehung"],
  "Scegli font": ["Choose font", "Elegir fuente", "Escolher fonte", "Schrift wählen"],
  "Scegli il font con l'anteprima": ["Choose the font with a preview", "Elige la fuente con vista previa", "Escolha a fonte com pré-visualização", "Schrift mit Vorschau wählen"],
  "Cerca per nome": ["Search by name", "Buscar por nombre", "Buscar por nome", "Nach Name suchen"],
  "Testo di prova": ["Sample text", "Texto de prueba", "Texto de teste", "Beispieltext"],
  "Dimensione": ["Size", "Tamaño", "Tamanho", "Größe"],
  "Nessun font trovato": ["No font found", "Ninguna fuente encontrada", "Nenhuma fonte encontrada", "Keine Schrift gefunden"],
  "Abbondanza predefinita": ["Default bleed", "Sangrado predeterminado", "Sangria padrão", "Standard-Beschnitt"],
  "Metodo di abbondanza": ["Bleed method", "Método de sangrado", "Método de sangria", "Beschnittmethode"],
  "L'abbondanza deve stare tra 0 e 20 mm": ["Bleed must be between 0 and 20 mm", "El sangrado debe estar entre 0 y 20 mm", "A sangria deve estar entre 0 e 20 mm", "Der Beschnitt muss zwischen 0 und 20 mm liegen"],
  // pannello impostazioni
  "Impose": ["Imposition", "Imposición", "Imposição", "Ausschießen"],
  "Cambia": ["Change", "Cambiar", "Alterar", "Ändern"],
  "nessun file": ["no file", "ningún archivo", "nenhum arquivo", "keine Datei"],
  "Modelli impose": ["Impose templates", "Modelos impose", "Modelos impose", "Impose-Vorlagen"],
  "Nome del modello": ["Template name", "Nombre del modelo", "Nome do modelo", "Name der Vorlage"],
  "Posizione X": ["Position X", "Posición X", "Posição X", "Position X"],
  "Posizione Y": ["Position Y", "Posición Y", "Posição Y", "Position Y"],
  "Nuova larghezza (0 = invariata)": ["New width (0 = unchanged)", "Nuevo ancho (0 = sin cambio)", "Nova largura (0 = sem alteração)", "Neue Breite (0 = unverändert)"],
  "Nuova altezza (0 = invariata)": ["New height (0 = unchanged)", "Nueva altura (0 = sin cambio)", "Nova altura (0 = sem alteração)", "Neue Höhe (0 = unverändert)"],
  "Allinea a sinistra": ["Align left", "Alinear a la izquierda", "Alinhar à esquerda", "Linksbündig"],
  "Centra": ["Center", "Centrar", "Centrar", "Zentrieren"],
  "Allinea a destra": ["Align right", "Alinear a la derecha", "Alinhar à direita", "Rechtsbündig"],
  "Layout": ["Layout", "Diseño", "Layout", "Layout"],
  "Modo": ["Mode", "Modo", "Modo", "Modus"],
  "Cut & stack": ["Cut & stack", "Cut & stack", "Cut & stack", "Cut & Stack"],
  "N-up": ["N-up", "N-up", "N-up", "N-up"],
  "Step & repeat": ["Step & repeat", "Step & repeat", "Step & repeat", "Step & Repeat"],
  "Punto metallico": ["Saddle stitch", "Grapa", "Grampo", "Rückstichheftung"],
  "Brossura": ["Perfect binding", "Rústica", "Brochura", "Klebebindung"],
  "Tile (poster)": ["Tile (poster)", "Mosaico (póster)", "Mosaico (pôster)", "Kacheln (Poster)"],
  "Solo pagine": ["Pages only", "Solo páginas", "Somente páginas", "Nur Seiten"],
  "Formato": ["Format", "Formato", "Formato", "Format"],
  "F.to personalizzato": ["Custom size", "Formato personalizado", "Formato personalizado", "Eigenes Format"],
  "Orientamento": ["Orientation", "Orientación", "Orientação", "Ausrichtung"],
  "Verticale": ["Portrait", "Vertical", "Vertical", "Hochformat"],
  "Orizzontale": ["Landscape", "Horizontal", "Horizontal", "Querformat"],
  "Larghezza": ["Width", "Ancho", "Largura", "Breite"],
  "Altezza": ["Height", "Alto", "Altura", "Höhe"],
  "Colonne": ["Columns", "Columnas", "Colunas", "Spalten"],
  "Righe": ["Rows", "Filas", "Linhas", "Zeilen"],
  "Colore segni di taglio": ["Crop mark color", "Color de las marcas de corte", "Cor das marcas de corte", "Farbe der Schnittmarken"],
  "Solo K (nero)": ["K only (black)", "Solo K (negro)", "Só K (preto)", "Nur K (Schwarz)"],
  "100% CMYK (quadricromia)": ["100% CMYK (four-colour)", "100 % CMYK (cuatricromía)", "100% CMYK (quadricromia)", "100 % CMYK (Vierfarb)"],
  "Sostituire gli interspazi modificati singolarmente con questo valore?": ["Replace the gaps edited individually with this value?", "¿Sustituir los espacios editados individualmente por este valor?", "Substituir os espaços editados individualmente por este valor?", "Einzeln geänderte Abstände durch diesen Wert ersetzen?"],
  "Sposta Y (+ giù, dall'alto)": ["Shift Y (down +, from top)", "Mover Y (abajo +, desde arriba)", "Mover Y (para baixo +, a partir do topo)", "Y verschieben (unten +, von oben)"],
  "Duplica pagine": ["Duplicate pages", "Duplicar páginas", "Duplicar páginas", "Seiten duplizieren"],
  "copie": ["copies", "copias", "cópias", "Kopien"],
  "Numero copie": ["Number of copies", "Número de copias", "Número de cópias", "Anzahl Kopien"],
  "Fascicolato (111, 222, 333…)": ["Collated (111, 222, 333…)", "Agrupado (111, 222, 333…)", "Agrupado (111, 222, 333…)", "Gruppiert (111, 222, 333…)"],
  "Non fascicolato (123, 123, 123…)": ["Not collated (123, 123, 123…)", "Sin agrupar (123, 123, 123…)", "Não agrupado (123, 123, 123…)", "Nicht gruppiert (123, 123, 123…)"],
  "fascicolato": ["collated", "agrupado", "agrupado", "gruppiert"],
  "non fascicolato": ["not collated", "sin agrupar", "não agrupado", "nicht gruppiert"],
  "Bianco e nero": ["Black and white", "Blanco y negro", "Preto e branco", "Schwarzweiß"],
  "Trasforma le pagine indicate da colore a bianco e nero (scala di grigi)": ["Turns the listed pages from colour to black and white (greyscale)", "Convierte las páginas indicadas de color a blanco y negro (escala de grises)", "Converte as páginas indicadas de cor para preto e branco (tons de cinza)", "Wandelt die angegebenen Seiten von Farbe in Schwarzweiß (Graustufen) um"],
  "Scrivi almeno un valore": ["Enter at least one value", "Escribe al menos un valor", "Escreva pelo menos um valor", "Mindestens einen Wert eingeben"],
  "Unisci": ["Join", "Unir", "Unir", "Verbinden"],
  "Le pagine scelte vengono unite due a due (la prima con la seconda, la terza con la quarta…). Le altre restano come sono. Il risultato è un nuovo file, scelto subito per il lavoro.": ["The chosen pages are joined two by two (first with second, third with fourth…). The others stay as they are. The result is a new file, selected for the job right away.", "Las páginas elegidas se unen de dos en dos (la primera con la segunda, la tercera con la cuarta…). Las demás no cambian. El resultado es un archivo nuevo, elegido de inmediato para el trabajo.", "As páginas escolhidas são unidas duas a duas (a primeira com a segunda, a terceira com a quarta…). As outras ficam como estão. O resultado é um novo ficheiro, escolhido logo para o trabalho.", "Die gewählten Seiten werden paarweise verbunden (erste mit zweiter, dritte mit vierter …). Die übrigen bleiben unverändert. Das Ergebnis ist eine neue Datei, die sofort für den Auftrag gewählt wird."],
  "Comprimi o espandi la barra impose": ["Collapse or expand the impose bar", "Contraer o expandir la barra de impose", "Recolher ou expandir a barra de impose", "Impose-Leiste ein- oder ausklappen"],
  "Comprimi o espandi la barra delle pagine": ["Collapse or expand the pages bar", "Contraer o expandir la barra de páginas", "Recolher ou expandir a barra de páginas", "Seitenleiste ein- oder ausklappen"],
  "Mostra o nascondi i righelli (zero in alto a sinistra)": ["Show or hide the rulers (zero at top left)", "Mostrar u ocultar las reglas (cero arriba a la izquierda)", "Mostrar ou ocultar as réguas (zero no canto superior esquerdo)", "Lineale ein- oder ausblenden (Null oben links)"],
  "Mostra o nascondi i righelli": ["Show or hide the rulers", "Mostrar u ocultar las reglas", "Mostrar ou ocultar as réguas", "Lineale ein- oder ausblenden"],
  "Preferenze…": ["Preferences…", "Preferencias…", "Preferências…", "Einstellungen…"],
  "Condizioni d'uso": ["Terms of use", "Condiciones de uso", "Condições de utilização", "Nutzungsbedingungen"],
  "Menu di Impose": ["Impose menu", "Menú de Impose", "Menu do Impose", "Impose-Menü"],
  "Pagina bianca": ["Blank page", "Página en blanco", "Página em branco", "Leere Seite"],
  "Ruota pagine": ["Rotate pages", "Girar páginas", "Girar páginas", "Seiten drehen"],
  "Leggi l'abbondanza dal PDF": ["Read bleed from the PDF", "Leer el sangrado del PDF", "Ler a sangria do PDF", "Anschnitt aus dem PDF lesen"],
  "Salva il PDF imposto": ["Save the imposed PDF", "Guardar el PDF impuesto", "Salvar o PDF imposto", "Imponiertes PDF speichern"],
  "Genero il PDF": ["Generating PDF", "Generando el PDF", "Gerando o PDF", "PDF wird erzeugt"],
  "Nel PDF non c'è un'abbondanza definita": ["No bleed defined in the PDF", "El PDF no define sangrado", "O PDF não define sangria", "Im PDF ist kein Anschnitt definiert"],
  "non incorporato": ["not embedded", "no incrustada", "não incorporada", "nicht eingebettet"],
  "Font non incorporati": ["Fonts not embedded", "Fuentes no incrustadas", "Fontes não incorporadas", "Nicht eingebettete Schriften"],
  "Tinte piatte": ["Spot colors", "Tintas planas", "Cores especiais", "Sonderfarben"],
  "Profili colore": ["Color profiles", "Perfiles de color", "Perfis de cor", "Farbprofile"],
  "Aggiungi pagine": ["Add pages", "Añadir páginas", "Adicionar páginas", "Seiten hinzufügen"],
  "Sposta prima della pagina:": ["Move before page:", "Mover antes de la página:", "Mover antes da página:", "Vor Seite verschieben:"],
  "Azioni sulle pagine": ["Page actions", "Acciones sobre páginas", "Ações nas páginas", "Seitenaktionen"],
  "Cronologia attività": ["Activity history", "Historial de actividad", "Histórico de atividades", "Aktivitätsverlauf"],
  "Nessuna attività registrata": ["No activity yet", "Sin actividad", "Nenhuma atividade", "Noch keine Aktivität"],
  "Torna a questo punto": ["Go back to this step", "Volver a este paso", "Voltar a este passo", "Zu diesem Schritt zurück"],
  "Ripristina fino a qui": ["Restore up to here", "Restaurar hasta aquí", "Restaurar até aqui", "Bis hierher wiederherstellen"],
  "Cancellando la cronologia il lavoro torna alle condizioni iniziali: tutte le operazioni e le impostazioni modificate saranno annullate. Continuare?": ["Clearing the history returns the job to its initial state: all operations and changed settings will be undone. Continue?", "Al borrar el historial el trabajo vuelve a su estado inicial: se anularán todas las operaciones y ajustes modificados. ¿Continuar?", "Ao apagar o histórico o trabalho volta ao estado inicial: todas as operações e ajustes alterados serão desfeitos. Continuar?", "Beim Löschen des Verlaufs kehrt der Auftrag in den Anfangszustand zurück: alle Vorgänge und geänderten Einstellungen werden rückgängig gemacht. Fortfahren?"],
  "Ripristina": ["Redo", "Rehacer", "Refazer", "Wiederholen"],
  "Cancella tutto": ["Clear all", "Borrar todo", "Limpar tudo", "Alles löschen"],
  "Rotazione riquadro": ["Slot rotation", "Rotación del recuadro", "Rotação do quadro", "Feldrotation"],
  "predefinito": ["default", "predeterminado", "padrão", "Standard"],
  "modificato": ["edited", "modificado", "modificado", "geändert"],
  "no": ["no", "no", "não", "nein"],
  "sì": ["yes", "sí", "sim", "ja"],
  "Sostituisci…": ["Replace…", "Sustituir…", "Substituir…", "Ersetzen…"],
  "Tinta piatta": ["Spot color", "Tinta plana", "Cor especial", "Sonderfarbe"],
  "Valori precompilati dal file (tinta al 100%)": ["Prefilled from the file (100% tint)", "Rellenado desde el archivo (tinta al 100%)", "Preenchido a partir do arquivo (tinta a 100%)", "Aus der Datei übernommen (100 % Tonwert)"],
  "Il file non indica un CMYK equivalente: scrivilo tu": ["The file gives no CMYK equivalent: enter one", "El archivo no indica CMYK equivalente: escríbelo", "O arquivo não indica CMYK equivalente: escreva", "Die Datei enthält kein CMYK-Äquivalent: bitte eingeben"],
  "Valori CMYK da 0 a 100": ["CMYK values 0 to 100", "Valores CMYK de 0 a 100", "Valores CMYK de 0 a 100", "CMYK-Werte 0 bis 100"],
  "Scrivi il nome della nuova tinta": ["Enter the new spot color name", "Escribe el nombre de la nueva tinta", "Escreva o nome da nova cor", "Name der neuen Sonderfarbe eingeben"],
  "Bianco e nero…": ["Black and white…", "Blanco y negro…", "Preto e branco…", "Schwarzweiß…"],
  "Deseleziona": ["Deselect", "Deseleccionar", "Desmarcar", "Abwählen"],
  "Seleziona tutte": ["Select all", "Seleccionar todas", "Selecionar todas", "Alle auswählen"],
  "Deseleziona tutte": ["Deselect all", "Deseleccionar todas", "Desmarcar todas", "Alle abwählen"],
  "selezionate": ["selected", "seleccionadas", "selecionadas", "ausgewählt"],
  "Scrivi le pagine": ["Enter the pages", "Escribe las páginas", "Escreva as páginas", "Seiten eingeben"],
  "Formato del lavoro (automatico)": ["Job size (automatic)", "Formato del trabajo (automático)", "Formato do trabalho (automático)", "Arbeitsformat (automatisch)"],
  "Leggi dal PDF": ["Read from PDF", "Leer del PDF", "Ler do PDF", "Aus PDF lesen"],
  "Espandi / comprimi la cronologia": ["Expand / collapse history", "Expandir / contraer el historial", "Expandir / recolher o histórico", "Verlauf ein-/ausklappen"],
  "sostituito": ["replaced", "sustituido", "substituído", "ersetzt"],
  "Font sostituiti": ["Replaced fonts", "Fuentes sustituidas", "Fontes substituídas", "Ersetzte Schriften"],
  "File danneggiato: struttura ricostruita in apertura, controlla il risultato": ["Damaged file: structure rebuilt on open, check the result", "Archivo dañado: estructura reconstruida al abrir, revisa el resultado", "Arquivo danificado: estrutura reconstruída ao abrir, confira o resultado", "Beschädigte Datei: Struktur beim Öffnen rekonstruiert, Ergebnis prüfen"],
  "Profili incorporati": ["Embedded profiles", "Perfiles incorporados", "Perfis incorporados", "Eingebettete Profile"],
  "Compatibilità RIP datati": ["Legacy RIP compatibility", "Compatibilidad con RIP antiguos", "Compatibilidade com RIP antigos", "Kompatibilität mit alten RIPs"],
  "Prova colore con profilo ICC": ["Soft proof with ICC profile", "Prueba de color con perfil ICC", "Prova de cor com perfil ICC", "Softproof mit ICC-Profil"],
  "Opzioni della prova colore": ["Soft proof options", "Opciones de la prueba de color", "Opções da prova de cor", "Softproof-Optionen"],
  "Prova colore": ["Soft proof", "Prueba de color", "Prova de cor", "Softproof"],
  "Separazioni": ["Separations", "Separaciones", "Separações", "Separationen"],
  "Profilo": ["Profile", "Perfil", "Perfil", "Profil"],
  "Profilo del documento (OutputIntent)": ["Document profile (OutputIntent)", "Perfil del documento (OutputIntent)", "Perfil do documento (OutputIntent)", "Dokumentprofil (OutputIntent)"],
  "Carica profilo ICC…": ["Load ICC profile…", "Cargar perfil ICC…", "Carregar perfil ICC…", "ICC-Profil laden…"],
  "Intento": ["Intent", "Intento", "Intenção", "Priorität"],
  "Colorimetrico relativo": ["Relative colorimetric", "Colorimétrico relativo", "Colorimétrico relativo", "Relativ farbmetrisch"],
  "Percettivo": ["Perceptual", "Perceptual", "Perceptual", "Wahrnehmung"],
  "Colorimetrico assoluto (carta)": ["Absolute colorimetric (paper)", "Colorimétrico absoluto (papel)", "Colorimétrico absoluto (papel)", "Absolut farbmetrisch (Papier)"],
  "Inchiostro": ["Ink", "Tinta", "Tinta", "Farbe"],
  "Sovrastampa simulata": ["Simulate overprint", "Simular sobreimpresión", "Simular sobreimpressão", "Überdrucken simulieren"],
  "Simulazione approssimata (fusione Multiply)": ["Approximate simulation (Multiply blend)", "Simulación aproximada (fusión Multiply)", "Simulação aproximada (mesclagem Multiply)", "Näherung (Multiplizieren)"],
  "TrimBox assente: si usa la CropBox come rifilo": ["TrimBox missing: CropBox is used as trim", "TrimBox ausente: se usa la CropBox como recorte", "TrimBox ausente: usa-se a CropBox como corte", "TrimBox fehlt: CropBox gilt als Beschnitt"],
  "TrimBox fuori dalla pagina (MediaBox)": ["TrimBox outside the page (MediaBox)", "TrimBox fuera de la página (MediaBox)", "TrimBox fora da página (MediaBox)", "TrimBox außerhalb der Seite (MediaBox)"],
  "TrimBox fuori dalla BleedBox": ["TrimBox outside the BleedBox", "TrimBox fuera de la BleedBox", "TrimBox fora da BleedBox", "TrimBox außerhalb der BleedBox"],
  "BleedBox fuori dalla pagina (MediaBox)": ["BleedBox outside the page (MediaBox)", "BleedBox fuera de la página (MediaBox)", "BleedBox fora da página (MediaBox)", "BleedBox außerhalb der Seite (MediaBox)"],
  "CropBox fuori dalla MediaBox": ["CropBox outside the MediaBox", "CropBox fuera de la MediaBox", "CropBox fora da MediaBox", "CropBox außerhalb der MediaBox"],
  "Box con area nulla o negativa": ["Box with zero or negative area", "Box con área nula o negativa", "Box com área nula ou negativa", "Box mit Fläche null oder negativ"],
  "Nessun OutputIntent (condizione di stampa)": ["No OutputIntent (print condition)", "Sin OutputIntent (condición de impresión)", "Sem OutputIntent (condição de impressão)", "Kein OutputIntent (Druckbedingung)"],
  "Contiene colori RGB": ["Contains RGB colors", "Contiene colores RGB", "Contém cores RGB", "Enthält RGB-Farben"],
  "Usa trasparenze (ammesse solo da PDF/X-4)": ["Uses transparency (only allowed from PDF/X-4)", "Usa transparencias (solo admitidas desde PDF/X-4)", "Usa transparências (só permitidas a partir do PDF/X-4)", "Verwendet Transparenz (erst ab PDF/X-4 erlaubt)"],
  "Contiene livelli: quelli spenti in stampa vengono rimossi dall'impose": ["Contains layers: those off for printing are removed by the imposition", "Contiene capas: las desactivadas para impresión se eliminan", "Contém camadas: as desligadas para impressão são removidas", "Enthält Ebenen: für den Druck ausgeblendete werden entfernt"],
  "Inchiostri": ["Inks", "Tintas", "Tintas", "Farben"],
  "Annullando la divisione si perdono anche le attività successive. Continuare?": ["Undoing the split also discards the later activities. Continue?", "Deshacer la división descarta también las actividades posteriores. ¿Continuar?", "Desfazer a divisão descarta também as atividades seguintes. Continuar?", "Das Rückgängigmachen der Teilung verwirft auch die späteren Aktivitäten. Fortfahren?"],
  "verticale": ["vertical", "vertical", "vertical", "vertikal"],
  "orizzontale": ["horizontal", "horizontal", "horizontal", "horizontal"],
  "+ pagine": ["+ pages", "+ páginas", "+ páginas", "+ Seiten"],
  "Scorrimento (Creep)": ["Creep", "Creep (desplazamiento)", "Deslocamento (creep)", "Schiebung (Creep)"],
  "Carta leggera": ["Light paper", "Papel ligero", "Papel leve", "Leichtes Papier"],
  "Carta pesante": ["Heavy paper", "Papel pesado", "Papel pesado", "Schweres Papier"],
  "Personalizzato": ["Custom", "Personalizado", "Personalizado", "Benutzerdefiniert"],
  "Assistente…": ["Assistant…", "Asistente…", "Assistente…", "Assistent…"],
  "Assistente scorrimento (Creep)": ["Creep assistant", "Asistente de creep", "Assistente de creep", "Creep-Assistent"],
  "Valori predefiniti": ["Default values", "Valores predeterminados", "Valores padrão", "Standardwerte"],
  "Valori di scorrimento…": ["Creep values…", "Valores de creep…", "Valores de creep…", "Creep-Werte…"],
  "Ripristina valori di fabbrica": ["Restore factory values", "Restaurar valores de fábrica", "Restaurar valores de fábrica", "Werkseinstellungen wiederherstellen"],
  "La pagina è più grande del foglio": ["The page is larger than the sheet", "La página es mayor que la hoja", "A página é maior que a folha", "Die Seite ist größer als der Bogen"],
  "Interspazio": ["Gap", "Espacio", "Espaço", "Abstand"],
  "Riempi il foglio": ["Fill the sheet", "Rellenar la hoja", "Preencher a folha", "Bogen füllen"],
  "Fronte/retro": ["Duplex", "Doble cara", "Frente e verso", "Duplex"],
  "Segnatura": ["Signature", "Signatura", "Caderno", "Lage"],
  "Creep": ["Creep", "Creep", "Creep", "Creep"],
  "Sovrapposizione": ["Overlap", "Solapamiento", "Sobreposição", "Überlappung"],
  "Margine foglio": ["Sheet margin", "Margen de la hoja", "Margem da folha", "Bogenrand"],
  "Origine": ["Source", "Origen", "Origem", "Quelle"],
  "Già nel PDF": ["Already in the PDF", "Ya en el PDF", "Já no PDF", "Bereits im PDF"],
  "Genera: specchia": ["Generate: mirror", "Generar: reflejar", "Gerar: espelhar", "Erzeugen: spiegeln"],
  "Genera: scala": ["Generate: scale", "Generar: escalar", "Gerar: escalar", "Erzeugen: skalieren"],
  "Segni di taglio": ["Crop marks", "Marcas de corte", "Marcas de corte", "Schnittmarken"],
  "Mostra": ["Show", "Mostrar", "Mostrar", "Anzeigen"],
  "Lunghezza": ["Length", "Longitud", "Comprimento", "Länge"],
  "Spessore pt": ["Thickness pt", "Grosor pt", "Espessura pt", "Stärke pt"],
  "Distanza": ["Distance", "Distancia", "Distância", "Abstand"],
  "Segni di piega": ["Fold marks", "Marcas de plegado", "Marcas de dobra", "Falzmarken"],
  "Rifila, sposta, ridimensiona": ["Trim, shift, resize", "Recortar, mover, redimensionar", "Refilar, mover, redimensionar", "Beschneiden, verschieben, skalieren"],
  "Rifila sinistra": ["Trim left", "Recortar izquierda", "Refilar esquerda", "Links beschneiden"],
  "Rifila destra": ["Trim right", "Recortar derecha", "Refilar direita", "Rechts beschneiden"],
  "Rifila alto": ["Trim top", "Recortar arriba", "Refilar acima", "Oben beschneiden"],
  "Rifila basso": ["Trim bottom", "Recortar abajo", "Refilar abaixo", "Unten beschneiden"],
  "Sposta X": ["Shift X", "Mover X", "Mover X", "X verschieben"],
  "Sposta Y (+ su)": ["Shift Y (up +)", "Mover Y (arriba +)", "Mover Y (para cima +)", "Y verschieben (oben +)"],
  "Nuova L (0=no)": ["New W (0 = no)", "Nuevo ancho (0 = no)", "Nova L (0 = não)", "Neue B (0 = nein)"],
  "Nuova H (0=no)": ["New H (0 = no)", "Nuevo alto (0 = no)", "Nova A (0 = não)", "Neue H (0 = nein)"],
  "Testo e numeri (Bates)": ["Text and numbers (Bates)", "Texto y números (Bates)", "Texto e números (Bates)", "Text und Nummern (Bates)"],
  "Testo": ["Text", "Texto", "Texto", "Text"],
  "Pagine": ["Pages", "Páginas", "Páginas", "Seiten"],
  "Dimensione (pt)": ["Size (pt)", "Tamaño (pt)", "Tamanho (pt)", "Größe (pt)"],
  "Font": ["Font", "Fuente", "Fonte", "Schrift"],
  "Cifre": ["Digits", "Cifras", "Dígitos", "Stellen"],
  "Allineamento": ["Alignment", "Alineación", "Alinhamento", "Ausrichtung"],
  "Sinistra": ["Left", "Izquierda", "Esquerda", "Links"],
  "Centro": ["Center", "Centro", "Centro", "Mitte"],
  "Destra": ["Right", "Derecha", "Direita", "Rechts"],
  "Mascheratura (nastro bianco)": ["Masking (white tape)", "Enmascarado (cinta blanca)", "Máscara (fita branca)", "Abdeckung (weißes Band)"],
  "Sovrapponi PDF": ["Overlay PDF", "Superponer PDF", "Sobrepor PDF", "PDF überlagern"],
  "File": ["File", "Archivo", "Arquivo", "Datei"],
  "Su pagine": ["On pages", "En páginas", "Nas páginas", "Auf Seiten"],
  "Scala": ["Scale", "Escala", "Escala", "Skalierung"],
  "Nessuna": ["None", "Ninguno", "Nenhum", "Keine"],
  "Salva PDF": ["Save PDF", "Guardar PDF", "Salvar PDF", "PDF speichern"],
  "Lavori": ["Jobs", "Trabajos", "Trabalhos", "Aufträge"],
  // pannello pagine
  "Ordina pagine…": ["Arrange pages…", "Ordenar páginas…", "Ordenar páginas…", "Seiten anordnen…"],
  "Abbondanze…": ["Bleed…", "Sangrados…", "Sangrias…", "Beschnitt…"],
  "Elimina": ["Delete", "Eliminar", "Excluir", "Löschen"],
  "Duplica": ["Duplicate", "Duplicar", "Duplicar", "Duplizieren"],
  "Ruota": ["Rotate", "Girar", "Girar", "Drehen"],
  "Inverti": ["Reverse", "Invertir", "Inverter", "Umkehren"],
  "Estrai": ["Extract", "Extraer", "Extrair", "Extrahieren"],
  "Sposta in": ["Move to", "Mover a", "Mover para", "Verschieben nach"],
  "+ Bianca in": ["+ Blank at", "+ En blanco en", "+ Em branco em", "+ Leer bei"],
  "Posizione": ["Position", "Posición", "Posição", "Position"],
  "Quantità": ["Quantity", "Cantidad", "Quantidade", "Anzahl"],
  "Inserisci da file / riordina": ["Insert from file / reorder", "Insertar de archivo / reordenar", "Inserir de arquivo / reordenar", "Aus Datei einfügen / neu ordnen"],
  "Inserisci in posizione": ["Insert at position", "Insertar en posición", "Inserir na posição", "An Position einfügen"],
  "Riordina": ["Reorder", "Reordenar", "Reordenar", "Neu ordnen"],
  "Annulla ultima": ["Undo last", "Deshacer última", "Desfazer última", "Letzte rückgängig"],
  "1-3,5,ultima · pari · dispari": ["1-3,5,last · even · odd", "1-3,5,última · pares · impares", "1-3,5,última · pares · ímpares", "1-3,5,letzte · gerade · ungerade"],
  "pagine del file: tutte": ["file pages: all", "páginas del archivo: todas", "páginas do arquivo: todas", "Dateiseiten: alle"],
  "regola, es. 4 1 2 3": ["rule, e.g. 4 1 2 3", "regla, p. ej. 4 1 2 3", "regra, ex. 4 1 2 3", "Regel, z. B. 4 1 2 3"],
  "di": ["of", "de", "de", "von"],
  "tutte": ["all", "todas", "todas", "alle"],
  "in posizione": ["at position", "en la posición", "na posição", "an Position"],
  "prima di": ["before", "antes de", "antes de", "vor"],
  "Pagine bianche": ["Blank pages", "Páginas en blanco", "Páginas em branco", "Leerseiten"],
  "Inserisci file": ["Insert file", "Insertar archivo", "Inserir arquivo", "Datei einfügen"],
  "Sposta": ["Move", "Mover", "Mover", "Verschieben"],
  "Scegli un PDF": ["Choose a PDF", "Elige un PDF", "Escolha um PDF", "PDF wählen"],
  "Seleziona o scrivi le pagine": ["Select or type the pages", "Selecciona o escribe las páginas", "Selecione ou digite as páginas", "Seiten auswählen oder eingeben"],
  "Seleziona le pagine": ["Select the pages", "Selecciona las páginas", "Selecione as páginas", "Seiten auswählen"],
  "Attendi l'anteprima": ["Wait for the preview", "Espera la vista previa", "Aguarde a pré-visualização", "Auf die Vorschau warten"],
  // finestre
  "Ordina pagine": ["Arrange pages", "Ordenar páginas", "Ordenar páginas", "Seiten anordnen"],
  "Ruota 180°": ["Rotate 180°", "Girar 180°", "Girar 180°", "180° drehen"],
  "Bianca prima": ["Blank before", "En blanco antes", "Em branco antes", "Leer davor"],
  "Ordine automatico": ["Automatic order", "Orden automático", "Ordem automática", "Automatische Reihenfolge"],
  "Annulla": ["Cancel", "Cancelar", "Cancelar", "Abbrechen"],
  "Ripeti": ["Redo", "Rehacer", "Refazer", "Wiederholen"],
  "Clic per selezionare, Maiusc+clic per un intervallo, trascina per spostare una pagina.": ["Click to select, Shift+click for a range, drag to move a page.", "Clic para seleccionar, Mayús+clic para un rango, arrastra para mover una página.", "Clique para selecionar, Shift+clique para um intervalo, arraste para mover uma página.", "Klicken zum Auswählen, Umschalt+Klick für einen Bereich, ziehen zum Verschieben."],
  "Chiudi senza applicare": ["Close without applying", "Cerrar sin aplicar", "Fechar sem aplicar", "Schließen ohne Anwenden"],
  "Applica": ["Apply", "Aplicar", "Aplicar", "Anwenden"],
  "Abbondanze": ["Bleed", "Sangrados", "Sangrias", "Beschnitt"],
  "Misura": ["Size", "Medida", "Medida", "Maß"],
  "Metodo": ["Method", "Método", "Método", "Methode"],
  "Già nel PDF (solo rifilo)": ["Already in the PDF (trim only)", "Ya en el PDF (solo corte)", "Já no PDF (somente refile)", "Bereits im PDF (nur Beschnitt)"],
  "Genera specchiando i bordi": ["Generate by mirroring the edges", "Generar reflejando los bordes", "Gerar espelhando as bordas", "Durch Spiegeln der Ränder erzeugen"],
  "Genera ingrandendo": ["Generate by enlarging", "Generar ampliando", "Gerar ampliando", "Durch Vergrößern erzeugen"],
  "Si applica a tutte le pagine del lavoro.": ["Applies to all pages of the job.", "Se aplica a todas las páginas del trabajo.", "Aplica-se a todas as páginas do trabalho.", "Gilt für alle Seiten des Auftrags."],
  // preferenze
  "Lingua": ["Language", "Idioma", "Idioma", "Sprache"],
  "Unità di misura": ["Units", "Unidades", "Unidades", "Maßeinheit"],
  "Sistema metrico (mm)": ["Metric (mm)", "Sistema métrico (mm)", "Sistema métrico (mm)", "Metrisch (mm)"],
  "Pollici (in)": ["Inches (in)", "Pulgadas (in)", "Polegadas (in)", "Zoll (in)"],
  "Formati carta": ["Paper sizes", "Formatos de papel", "Formatos de papel", "Papierformate"],
  "Europei (A4, A3, SRA3…)": ["European (A4, A3, SRA3…)", "Europeos (A4, A3, SRA3…)", "Europeus (A4, A3, SRA3…)", "Europäisch (A4, A3, SRA3…)"],
  "Inglesi (Letter, Legal, Tabloid…)": ["US/UK (Letter, Legal, Tabloid…)", "Anglosajones (Letter, Legal, Tabloid…)", "Anglo-saxões (Letter, Legal, Tabloid…)", "Angloamerikanisch (Letter, Legal, Tabloid…)"],
  "Font aggiuntivi": ["Additional fonts", "Fuentes adicionales", "Fontes adicionais", "Zusätzliche Schriften"],
  "Carica font…": ["Upload font…", "Cargar fuente…", "Carregar fonte…", "Schrift laden…"],
  "Il testo delle Condizioni d'uso resta in italiano: fa fede la versione italiana.": ["The Terms of Use remain in Italian: the Italian version prevails.", "El texto de las Condiciones de uso permanece en italiano: prevalece la versión italiana.", "O texto das Condições de uso permanece em italiano: prevalece a versão italiana.", "Die Nutzungsbedingungen bleiben auf Italienisch: maßgeblich ist die italienische Fassung."],
};

const tr = new WeakMap(); // nodo di testo -> { it: originale italiano, shown: testo mostrato }
const ATTRS = ["placeholder", "title", "aria-label"];
const t = s => (prefs.lang === "it" ? s : T[s]?.[LANG_IDX[prefs.lang]] ?? s);

function translateText(n) {
  const cur = n.data, rec = tr.get(n);
  const it = rec && cur === rec.shown ? rec.it : cur; // testo cambiato da fuori: è un nuovo originale
  const core = it.trim();
  if (!core) return;
  const out = it.replace(core, t(core));
  if (out !== cur) n.data = out;
  tr.set(n, { it, shown: out });
}
const trAttr = new WeakMap(); // elemento -> { attributo: { it, shown } }
function translateAttrs(el) {
  for (const a of ATTRS) {
    if (!el.hasAttribute?.(a)) continue;
    const recs = trAttr.get(el) || {}, rec = recs[a], cur = el.getAttribute(a);
    const it = rec && cur === rec.shown ? rec.it : cur;
    const out = t(it);
    if (out !== cur) el.setAttribute(a, out);
    recs[a] = { it, shown: out }; trAttr.set(el, recs);
  }
}
function translate(root = document.body) {
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let n = w.currentNode; n; n = w.nextNode()) {
    if (n.nodeType === 3) { if (n.parentNode.closest("#terms, script, style")) continue; translateText(n); }
    else translateAttrs(n);
  }
}
new MutationObserver(ms => {
  if (prefs.lang === "it") return;
  for (const m of ms) {
    if (m.type === "characterData") m.target.parentNode && !m.target.parentNode.closest("#terms") && translateText(m.target);
    else for (const n of m.addedNodes) n.nodeType === 3 ? translateText(n) : n.nodeType === 1 && translate(n);
  }
}).observe(document.body, { childList: true, subtree: true, characterData: true });

// unità accanto alle etichette delle misure; i valori già scritti vengono convertiti
function applyUnits(from) {
  for (const n of LENGTH) {
    const el = form.elements[n];
    if (from && from !== prefs.units && el.value !== "") el.value = fromMm(from === "in" ? Number(el.value) * 25.4 : Number(el.value));
  }
  for (const u of document.querySelectorAll(".u")) u.textContent = ` (${unit()})`;
}
function applyPrefs(prev = {}) {
  document.documentElement.lang = prefs.lang;
  translate();
  applyUnits(prev.units);
  const keep = form.elements.preset.value;
  fillFormats();
  if (prev.paper && prev.paper !== prefs.paper && keep !== CUSTOM) syncPreset();
  applyBleedDefault();
  if (!$("#iview").hidden) { if (imp.info) drawOverlay(); changed(); }
}

// i lavori nuovi partono con l'abbondanza predefinita; un lavoro aperto non viene toccato
function applyBleedDefault() {
  if (val("input_id")) return;
  form.elements.bleed.value = fromMm(prefs.bleed);
  form.elements.bleed_mode.value = prefs.bleed_mode;
  form.elements.mark_color.value = prefs.mark_color;
  form.elements.creep_kind.value = prefs.creep_kind;
  if (typeof syncCreep === "function") syncCreep();
}

async function loadPrefs() {
  let saved = {};
  try { saved = await (await fetch("/api/desktop/prefs")).json(); } catch { /* server: niente file locale */ }
  if (!saved.lang) { try { saved = JSON.parse(localStorage.getItem("vdp-prefs")) || {}; } catch { saved = {}; } }
  for (const k of Object.keys(prefs)) if (saved[k] !== undefined) prefs[k] = saved[k];
  applyPrefs();
}
async function savePrefs() {
  try { localStorage.setItem("vdp-prefs", JSON.stringify(prefs)); } catch { /* facoltativo */ }
  if (isDesk) await api("desktop/prefs", prefs).catch(() => {});
}

const prefsdlg = $("#prefsdlg");
$("#prefsbtn").onclick = () => {
  for (const k of Object.keys(prefs)) if (prefsdlg.querySelector(`[name=${k}]`)) prefsdlg.querySelector(`[name=${k}]`).value = k === "bleed" ? fromMm(prefs.bleed) : prefs[k];
  fetch("/api/version").then(r => r.json()).then(v => { $("#appver").textContent = `${t("Versione")} ${v.label}`; }).catch(() => {});
  prefsdlg.showModal();
};
prefsdlg.addEventListener("change", e => {
  if (!e.target.name) return;
  const prev = { ...prefs };
  if (e.target.name === "bleed") {
    const mm = toMm(e.target.value);
    if (!(mm >= 0 && mm <= 20)) return toast(t("L'abbondanza deve stare tra 0 e 20 mm"));
    prefs.bleed = Math.round(mm * 100) / 100;
  } else prefs[e.target.name] = e.target.value;
  applyPrefs(prev); savePrefs();
});
$("#prefsok").onclick = () => prefsdlg.close();
