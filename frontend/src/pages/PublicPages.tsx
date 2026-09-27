import { Link } from "react-router";
import { ArrowRight, ArrowUpRight, Check, FileText, Layers, ShieldCheck } from "lucide-react";
import tidebound from "../assets/illustrations/tidebound.svg";
import neonRelay from "../assets/illustrations/neon-relay.svg";
import moss from "../assets/illustrations/moss-and-mechanisms.svg";
import { buttonVariants } from "../components/ui/button";
import { GameRibbon } from "../components/GameRibbon";

const illustrations = [
  { title: "Tidebound", kind: "Coastal adventure", image: tidebound },
  { title: "Neon Relay", kind: "Arcade racing", image: neonRelay },
  { title: "Moss & Mechanisms", kind: "Woodland puzzle", image: moss }
];
export function OverviewPage() {
  return <>
    <GameRibbon />
    <section className="gml-hero" aria-labelledby="page-heading">
      <div className="gml-hero-copy">
        <p className="gml-kicker"><span /> A clearer view of the game</p>
        <h1 id="page-heading" tabIndex={-1}>Know the game.<br /><em>Trace the evidence.</em></h1>
        <p className="gml-hero-description">Bring game identity, store context, player voices, critics and pricing into one readable research report. Keep the sources. Keep the limitations.</p>
        <div className="gml-hero-actions">
          <Link to="/research" className={buttonVariants({ variant: "default", size: "lg" })}>Research a game <ArrowRight aria-hidden="true" /></Link>
          <Link to="/methodology" className="gml-editorial-link">Explore the methodology <ArrowUpRight size={18} aria-hidden="true" /></Link>
        </div>
        <p className="gml-access-note"><ShieldCheck size={16} aria-hidden="true" /> Research requires an eligible account and an admitted scope. Registration may be closed.</p>
      </div>
      <figure className="gml-hero-art"><img src={tidebound} alt="Original fictional coastal landscape with a lighthouse above the sea" width="960" height="600" />
        <figcaption><span>Illustrative world / 01</span><strong>Tidebound</strong><span>Original concept artwork · Not a game report</span></figcaption>
      </figure>
    </section>
    <section className="gml-editorial-section" aria-labelledby="research-promise">
      <div className="gml-section-heading"><div><p className="gml-kicker">From question to evidence</p><h2 id="research-promise">One game.<br />A more considered view.</h2></div>
        <p>Find the right identity first. See the available scope before running research. Read what the evidence supports—and where it stops.</p>
      </div>
      <ol className="gml-method-steps">
        <li><span className="gml-step-number">01</span><h3>Resolve the identity</h3><p>Review the title, platforms and source matches. Confirm the exact game, including its Steam identity where available.</p></li>
        <li><span className="gml-step-number">02</span><h3>Set the research in motion</h3><p>Review source scope, eligibility and saved-report space. Only your explicit Generate action starts an admitted report.</p></li>
        <li><span className="gml-step-number">03</span><h3>Follow every claim</h3><p>Read the report, inspect its evidence and retain the original exports. A saved joint report also has a complete PDF edition.</p></li>
      </ol>
    </section>
    <section className="gml-concept-section" aria-labelledby="different-games">
      <div className="gml-section-heading"><div><p className="gml-kicker">Built around the game</p><h2 id="different-games">Different worlds.<br />The same research discipline.</h2></div>
        <p>Artwork gives a game its context. Evidence gives research its footing. These three original fictional worlds illustrate the visual system; they carry no research claims.</p></div>
      <div className="gml-art-grid">{illustrations.map(item => <figure key={item.title}>
        <img src={item.image} alt={item.title + ": original fictional " + item.kind.toLowerCase() + " illustration"} width="960" height="600" loading="lazy" />
        <figcaption><span>{item.kind}</span><h3>{item.title}</h3><small>Original illustration · Fictional game</small></figcaption>
      </figure>)}</div>
    </section>
    <section className="gml-evidence-promise" aria-labelledby="retain-context">
      <Layers size={36} strokeWidth={1.25} aria-hidden="true" /><div><p className="gml-kicker">Research you can inspect</p><h2 id="retain-context">The context stays attached.</h2><p>Missing sources stay visible. Bounded player samples stay bounded. A new report is a separate record. Exporting a PDF does not run the model or refresh the facts.</p></div>
      <Link to="/methodology" className={buttonVariants({ variant: "outline" })}>Read our approach <ArrowRight aria-hidden="true" /></Link>
    </section>
  </>;
}
const sources = [
  ["IGDB", "Game profile", "Identity and descriptive game metadata. An identity match is not report evidence until acquired for the report."],
  ["Wikidata", "Structured context", "Linked descriptive facts, kept with their attribution and limitations."],
  ["Steam", "Store & player feedback", "Two separate streams: public store context and bounded English / Simplified Chinese player samples. Store text is marketing; reviews are not representative of all players."],
  ["OpenCritic", "Professional criticism", "Attributed critic measurements and available context. Scores do not establish sales or market success."],
  ["IsThereAnyDeal", "Pricing & promotions", "Qualified offers with currency, store, region and collection time. A price snapshot is not a price trend."]
];
export function MethodologyPage() {
  return <article className="gml-methodology gml-page-width">
    <header className="gml-page-intro"><p className="gml-kicker">Methodology & limitations</p><h1 id="page-heading" tabIndex={-1}>Make the evidence<br />part of the story.</h1><p>GameMarketLens brings bounded source material into an inspectable report. It does not turn missing information into certainty.</p></header>
    <div className="gml-methodology-grid"><aside><nav aria-label="Methodology contents"><a href="#source-scope">Source scope</a><a href="#claims">Facts and interpretation</a><a href="#reports">Saved reports</a><a href="#access">Access and privacy</a></nav></aside>
    <div className="gml-prose"><section id="source-scope"><h2>Five providers. Six distinct streams.</h2><p>A joint report requests the admitted streams for one verified game. Each stream keeps its own outcome. A limited report can be useful when only one substantive stream is available; its missing evidence remains explicit.</p>
      <div className="gml-source-list">{sources.map(([name, kind, description]) => <section key={name}><div><h3>{name}</h3><span>{kind}</span></div><p>{description}</p></section>)}</div></section>
      <section id="claims"><h2>Facts, synthesis and unknowns.</h2><p>Report claims link back to retained structured facts and source records. Evidence includes facts that were not selected into a claim. Saved limitations and suggested next checks do not add new game facts.</p>
        <ul className="gml-check-list"><li><Check aria-hidden="true" /> Missing or unknown values are never displayed as zero.</li><li><Check aria-hidden="true" /> A source limit does not become a whole-market conclusion.</li><li><Check aria-hidden="true" /> Model synthesis remains distinguishable from attributed evidence.</li></ul></section>
      <section id="reports"><h2>A report is a saved observation.</h2><p>A joint report contains 14 sections, including evidence and limitations. The original JSON and Markdown retain the saved content. A PDF is a presentation of that same saved research, with no new research call.</p><p>Your library holds up to five reports. New same-scope work creates a separate child; a browser supplement creates a new report root. Nothing silently overwrites or evicts an existing report. Deleting a report is explicit and does not remove downloads or independent backups.</p><div className="gml-method-callout"><FileText aria-hidden="true" /><p>Check the collection and generation dates before relying on a report. Downloading does not make its facts current.</p></div></section>
      <section id="access"><h2>Access is separate from eligibility.</h2><p>Sign-in uses the existing secure identity provider. Account activation does not grant research credit or source permissions. Registration, research availability and per-source admission remain controlled independently.</p><p>Private workspace state is held in memory. Session checks temporarily conceal it; an invalidated session clears it. Files you explicitly downloaded remain on your device.</p><p>The optional Steam extension transfers only the allowed public store-page fields after your explicit action. You can research without installing it. Receiving a page is not the same as generating or saving a report.</p></section>
    </div></div>
  </article>;
}
export function AccountPageIntro() {
  return <header className="gml-page-intro gml-page-width"><p className="gml-kicker">Your workspace</p><h1 id="page-heading" tabIndex={-1}>Account & security</h1><p>Review your current access and manage application sessions. Research eligibility and saved-report capacity are separate from signing in.</p></header>;
}
export function NotFoundPage() {
  return <section className="gml-page-intro gml-page-width"><p className="gml-kicker">Page unavailable</p><h1 id="page-heading" tabIndex={-1}>This page is not here.</h1><p>Use the main navigation to return to your research workspace.</p><Link className={buttonVariants({variant:"default"})} to="/">Return to overview <ArrowRight aria-hidden="true" /></Link></section>;
}
