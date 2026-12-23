/**
 * LookForge kloon — het paneel van de bladwijzer.
 *
 * Het dashboard (Services › Kloon met je browser) maakt de bladwijzer uit `pagina.js` en dit
 * bestand: `(function () { …pagina.js… …dit bestand… cssthemaBladwijzer({ … }); })()`. Klik je
 * hem aan op een pagina van een app, dan legt hij die pagina vast en toont rechtsboven een
 * paneel met twee wegen naar cssthema:
 *
 * - **Opslaan in LookForge**: opent `/kloon/ontvang.html` van het dashboard in een venster en
 *   geeft de pagina door met `postMessage`, alleen aan de origin van het dashboard. Dat venster
 *   bewaart ze met jouw sessie; in de bladwijzer staat geen wachtwoord of API-key.
 * - **Downloaden**: een bestand `<host>-<pagina>.cssthema.json` voor Services › Webpagina
 *   uploaden. Altijd mogelijk, ook als de app geen venster naar LookForge toelaat
 *   (Cross-Origin-Opener-Policy) of de browser pop-ups blokkeert.
 *
 * De pagina van de app kan een strenge Content-Security-Policy hebben. Daarom: geen `<style>`,
 * geen `innerHTML`, geen netwerk naar LookForge; alle opmaak via `element.style` en het paneel
 * in een shadow root, zodat de CSS van de app het niet raakt. Het paneel heeft
 * `data-ct-kloon`: `pagina.js` slaat het over.
 *
 * Berichten (alle met `bron: "cssthema-kloon"`):
 *   venster → pagina   { type: "klaar" }                     het venster luistert
 *   pagina → venster   { type: "pagina", sleutel, naam, bestand }
 *   venster → pagina   { type: "opgeslagen", host, pagina } | { type: "fout", tekst }
 */
/* global cssthemaVastleggen */
/* exported cssthemaBladwijzer */
function cssthemaBladwijzer(instelling) {
  "use strict";

  var CSSTHEMA = instelling.cssthema;
  var BRON = "cssthema-kloon";
  var WACHT_OP_VENSTER = 12000;
  var TEKST = {
    nl: {
      titel: "LookForge · pagina vastleggen",
      privacy:
        "Je legt deze pagina vast zoals jij ze nu ziet. Sessies, cookies, tokens, wachtwoorden en wat je in velden typte gaan nooit mee. De teksten en beelden van de pagina (namen, bestandsnamen, foto's) wel, tenzij je ze vervangt.",
      kiesVoorbeeld: "Teksten en beelden vervangen door voorbeelden (aanbevolen)",
      kiesEcht: "Teksten en beelden van de pagina meenemen",
      vastleggen: "Vastleggen",
      voorbeeldGedaan: "Teksten en beelden zijn vervangen door voorbeelden.",
      bezig: "Bezig met vastleggen…",
      klaar:
        "Vastgelegd: {elementen} elementen, {sheets} stylesheets, {bestanden} afbeeldingen/fonts ({grootte}).",
      onleesbaar: "{n} stylesheet(s) van een andere host waren niet te lezen.",
      teGroot: "{n} bestand(en) pasten er niet meer bij.",
      naam: "Naam van de pagina",
      opslaan: "Opslaan in LookForge",
      download: "Downloaden",
      sluiten: "Sluiten",
      wachten: "Wacht op het venster van LookForge…",
      versturen: "Versturen naar LookForge…",
      opgeslagen: "Opgeslagen in LookForge als {pagina} van {host}.",
      geenVenster:
        "Het venster van LookForge antwoordt niet (pop-ups geblokkeerd, of deze app laat geen venster naar een andere site toe). Gebruik Downloaden en upload het bestand in Services › Webpagina uploaden.",
      gedownload: "Gedownload. Upload het bestand in LookForge bij Services › Webpagina uploaden.",
      fout: "Vastleggen mislukte: {tekst}",
    },
    en: {
      titel: "LookForge · capture page",
      privacy:
        "You capture this page the way you see it now. Sessions, cookies, tokens, passwords and what you typed into fields never come along. The texts and images of the page (names, file names, photos) do, unless you replace them.",
      kiesVoorbeeld: "Replace texts and images with examples (recommended)",
      kiesEcht: "Keep the texts and images of the page",
      vastleggen: "Capture",
      voorbeeldGedaan: "Texts and images were replaced with examples.",
      bezig: "Capturing…",
      klaar:
        "Captured: {elementen} elements, {sheets} stylesheets, {bestanden} images/fonts ({grootte}).",
      onleesbaar: "{n} stylesheet(s) on another host could not be read.",
      teGroot: "{n} file(s) no longer fitted.",
      naam: "Page name",
      opslaan: "Save to LookForge",
      download: "Download",
      sluiten: "Close",
      wachten: "Waiting for the LookForge window…",
      versturen: "Sending to LookForge…",
      opgeslagen: "Saved in LookForge as {pagina} of {host}.",
      geenVenster:
        "The LookForge window does not answer (pop-ups blocked, or this app does not allow a window to another site). Use Download and upload the file in Services › Upload a web page.",
      gedownload: "Downloaded. Upload the file in LookForge under Services › Upload a web page.",
      fout: "Capturing failed: {tekst}",
    },
  };
  var T = TEKST[instelling.taal] || TEKST.en;

  function tekst(sleutel, waarden) {
    return T[sleutel].replace(/\{(\w+)\}/g, function (heel, naam) {
      return waarden && naam in waarden ? String(waarden[naam]) : heel;
    });
  }

  function grootte(bytes) {
    if (bytes < 1024 * 1024) return Math.max(1, Math.round(bytes / 1024)) + " kB";
    return (bytes / 1024 / 1024).toFixed(1) + " MB";
  }

  /** `/admin/settings` → `admin-settings`; een hash-route (`#/nodes`) telt mee. */
  function paginaNaam() {
    var pad = location.pathname;
    var hash = location.hash;
    if (/^#!?\//.test(hash)) pad += "-" + hash.replace(/^#!?\//, "").split("?")[0];
    var naam = pad
      .toLowerCase()
      .replace(/\.(html?|php|aspx?)$/, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 60)
      .replace(/-+$/, "");
    return naam || "start";
  }

  // Een tweede klik op de bladwijzer: het oude paneel weg en opnieuw vastleggen.
  if (typeof window.__cssthemaKloonWeg === "function") window.__cssthemaKloonWeg();

  var gastheer = document.createElement("div");
  gastheer.setAttribute("data-ct-kloon", "1");
  gastheer.style.cssText =
    "all:initial;position:fixed;top:16px;right:16px;z-index:2147483647;width:340px;max-width:calc(100vw - 32px)";
  var wortel = gastheer.attachShadow ? gastheer.attachShadow({ mode: "open" }) : gastheer;

  function maak(tag, stijl, inhoud) {
    var element = document.createElement(tag);
    if (stijl) element.style.cssText = stijl;
    if (inhoud !== undefined) element.textContent = inhoud;
    return element;
  }

  var LETTER = "font:13px/1.5 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;";
  var KNOP =
    LETTER +
    "cursor:pointer;border-radius:7px;padding:6px 12px;border:1px solid #3d4654;background:#232a35;color:#e8ecf2;";
  var doos = maak(
    "div",
    LETTER +
      "box-sizing:border-box;background:#161a21;color:#e8ecf2;border:1px solid #3d4654;border-radius:12px;padding:12px 14px;box-shadow:0 12px 40px rgba(0,0,0,.55);display:flex;flex-direction:column;gap:9px",
  );
  doos.setAttribute("role", "dialog");
  doos.setAttribute("aria-label", T.titel);
  var kop = maak("div", "display:flex;align-items:center;justify-content:space-between;gap:8px");
  kop.appendChild(maak("strong", "font-weight:700;color:#fff", T.titel));
  var kruis = maak(
    "button",
    LETTER +
      "cursor:pointer;border:0;background:transparent;color:#9aa4b2;font-size:18px;line-height:1;padding:0 2px",
    "×",
  );
  kruis.setAttribute("type", "button");
  kruis.setAttribute("aria-label", T.sluiten);
  kop.appendChild(kruis);
  var status = maak("div", "color:#c8d0dc;overflow-wrap:anywhere;display:none", T.bezig);
  status.setAttribute("role", "status");
  // Eerst kiezen wat er meegaat; pas daarna leggen we vast (persoonlijke gegevens alleen bewust).
  var keuze = maak("div", "display:flex;flex-direction:column;gap:7px");
  keuze.appendChild(maak("div", "color:#c8d0dc;overflow-wrap:anywhere", T.privacy));
  function optie(waarde, inhoud, aan) {
    var regel = maak("label", "display:flex;gap:7px;align-items:flex-start;cursor:pointer");
    var rondje = maak("input", "margin:3px 0 0;flex:none");
    rondje.setAttribute("type", "radio");
    rondje.setAttribute("name", "ct-kloon-keuze");
    rondje.value = waarde;
    rondje.checked = aan;
    regel.appendChild(rondje);
    regel.appendChild(maak("span", "overflow-wrap:anywhere", inhoud));
    keuze.appendChild(regel);
    return rondje;
  }
  var voorbeeldKeuze = optie("voorbeeld", T.kiesVoorbeeld, true);
  optie("echt", T.kiesEcht, false);
  var vastleggen = maak(
    "button",
    KNOP +
      "align-self:flex-start;background:#2f6fde;border-color:#2f6fde;color:#fff;font-weight:600",
    T.vastleggen,
  );
  vastleggen.setAttribute("type", "button");
  keuze.appendChild(vastleggen);
  var let_op = maak("div", "color:#f0b860;display:none;overflow-wrap:anywhere");
  var label = maak("label", "display:none;flex-direction:column;gap:3px;color:#9aa4b2");
  label.appendChild(maak("span", "", T.naam));
  var veld = maak(
    "input",
    LETTER +
      "box-sizing:border-box;width:100%;border-radius:7px;padding:6px 9px;border:1px solid #3d4654;background:#0f1218;color:#fff",
  );
  veld.setAttribute("type", "text");
  veld.setAttribute("maxlength", "60");
  veld.setAttribute("spellcheck", "false");
  veld.value = paginaNaam();
  label.appendChild(veld);
  var knoppen = maak("div", "display:none;flex-wrap:wrap;gap:8px");
  var opslaan = maak(
    "button",
    KNOP + "background:#2f6fde;border-color:#2f6fde;color:#fff;font-weight:600",
    T.opslaan,
  );
  opslaan.setAttribute("type", "button");
  var download = maak("button", KNOP, T.download);
  download.setAttribute("type", "button");
  knoppen.appendChild(opslaan);
  knoppen.appendChild(download);
  doos.appendChild(kop);
  doos.appendChild(keuze);
  doos.appendChild(status);
  doos.appendChild(let_op);
  doos.appendChild(label);
  doos.appendChild(knoppen);
  wortel.appendChild(doos);
  (document.body || document.documentElement).appendChild(gastheer);

  var gegevens = null;
  var venster = null;
  var klok = null;
  var kijker = null;
  // De pagina gaat naar het venster zodra dat "klaar" meldt; dat kan even duren als je in
  // LookForge eerst moet aanmelden.
  var teVersturen = false;

  function toon(regel, kleur) {
    status.textContent = regel;
    status.style.color = kleur || "#c8d0dc";
  }

  function naam() {
    return (
      veld.value
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "")
        .slice(0, 60) || "start"
    );
  }

  /** Het bestand zoals LookForge het leest (Services › Webpagina uploaden). */
  function bestand() {
    return JSON.stringify({
      cssthema_kloon: gegevens.versie,
      vastgelegd: new Date().toISOString(),
      url: gegevens.info.url,
      titel: gegevens.info.titel,
      pagina: naam(),
      snapshot: gegevens.snapshot,
      sheets: gegevens.sheets,
      info: gegevens.info,
      kleuren: gegevens.kleuren,
      stats: gegevens.stats,
    });
  }

  function opBericht(event) {
    var data = event.data;
    if (event.origin !== CSSTHEMA || !data || data.bron !== BRON) return;
    if (!venster || event.source !== venster) return;
    if (data.type === "klaar" && teVersturen && gegevens) {
      teVersturen = false;
      stopWachten();
      toon(T.versturen);
      venster.postMessage(
        {
          bron: BRON,
          type: "pagina",
          sleutel: instelling.sleutel,
          naam: naam(),
          bestand: bestand(),
        },
        CSSTHEMA,
      );
    } else if (data.type === "opgeslagen") {
      toon(
        tekst("opgeslagen", {
          pagina: String(data.pagina || naam()),
          host: String(data.host || location.hostname),
        }),
        "#7ddc9a",
      );
      opslaan.disabled = false;
    } else if (data.type === "fout") {
      toon(String(data.tekst || "").slice(0, 400), "#ff8f8f");
      opslaan.disabled = false;
    }
  }

  function stopWachten() {
    clearTimeout(klok);
    clearInterval(kijker);
  }

  /** Geen venster, of het antwoordt niet: de knop weer vrij en de weg via Downloaden. */
  function geenVenster() {
    stopWachten();
    opslaan.disabled = false;
    toon(T.geenVenster, "#f0b860");
  }

  function weg() {
    window.removeEventListener("message", opBericht);
    stopWachten();
    if (gastheer.parentNode) gastheer.parentNode.removeChild(gastheer);
    if (window.__cssthemaKloonWeg === weg) window.__cssthemaKloonWeg = undefined;
  }
  window.__cssthemaKloonWeg = weg;
  window.addEventListener("message", opBericht);
  kruis.addEventListener("click", weg);

  opslaan.addEventListener("click", function () {
    if (!gegevens) return;
    stopWachten();
    // In de klik zelf, anders houdt de browser het venster tegen.
    try {
      venster = window.open(
        CSSTHEMA + "/kloon/ontvang.html",
        "cssthema-kloon",
        "width=560,height=680",
      );
    } catch {
      venster = null;
    }
    if (!venster) {
      geenVenster();
      return;
    }
    teVersturen = true;
    opslaan.disabled = true;
    toon(T.wachten);
    // Een app met Cross-Origin-Opener-Policy krijgt het venster meteen als "gesloten" terug.
    kijker = setInterval(function () {
      if (teVersturen && venster.closed) geenVenster();
    }, 500);
    // Na een tijd de uitleg tonen; komt het venster later toch (na aanmelden), dan gaat de
    // pagina alsnog mee.
    klok = setTimeout(function () {
      if (teVersturen) geenVenster();
    }, WACHT_OP_VENSTER);
  });

  download.addEventListener("click", function () {
    if (!gegevens) return;
    var blob = new Blob([bestand()], { type: "application/json" });
    var adres = URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.href = adres;
    link.download = location.hostname + "-" + naam() + ".cssthema.json";
    link.setAttribute("data-ct-kloon", "1");
    link.style.cssText = "display:none";
    document.documentElement.appendChild(link);
    link.click();
    link.parentNode.removeChild(link);
    setTimeout(function () {
      URL.revokeObjectURL(adres);
    }, 60000);
    toon(T.gedownload, "#7ddc9a");
  });

  veld.addEventListener("keydown", function (event) {
    event.stopPropagation();
    if (event.key === "Enter") opslaan.click();
  });

  function legVast() {
    var anoniem = voorbeeldKeuze.checked;
    keuze.style.display = "none";
    status.style.display = "block";
    toon(T.bezig);
    cssthemaVastleggen({ elementen: false, anoniem: anoniem }).then(
      function (resultaat) {
        gegevens = resultaat;
        var b = resultaat.stats.bestanden;
        toon(
          tekst("klaar", {
            elementen: resultaat.stats.elementen,
            sheets: resultaat.sheets.length,
            bestanden: b.ingesloten,
            grootte: grootte(resultaat.snapshot.length + resultaat.sheets.join("").length),
          }),
        );
        var meldingen = [];
        if (resultaat.stats.onleesbareCss.length) {
          meldingen.push(tekst("onleesbaar", { n: resultaat.stats.onleesbareCss.length }));
        }
        if (b.te_groot) meldingen.push(tekst("teGroot", { n: b.te_groot }));
        if (anoniem) meldingen.unshift(T.voorbeeldGedaan);
        if (meldingen.length) {
          let_op.textContent = meldingen.join(" ");
          let_op.style.display = "block";
        }
        label.style.display = "flex";
        knoppen.style.display = "flex";
        opslaan.focus();
      },
      function (fout) {
        toon(
          tekst("fout", { tekst: String((fout && fout.message) || fout).slice(0, 300) }),
          "#ff8f8f",
        );
      },
    );
  }
  vastleggen.addEventListener("click", legVast);
  vastleggen.focus();
}
