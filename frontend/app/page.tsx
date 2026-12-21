import Link from "next/link";
import Orbit from "../components/Orbit";
import { AwyLogo, VoiceIcon } from "../components/AwyIcons";

export default function HomePage() {
  return <div className="launch">
    <header>
      <Link href="/" className="wordmark"><AwyLogo />AWY</Link>
      <nav aria-label="Explore">
        <Link href="/assistant?tab=finance">Finance</Link>
        <Link href="/assistant?tab=ownership_support">Ownership</Link>
        <Link href="/staff">Dealerships</Link>
      </nav>
      <Link className="outline-pill" href="/login">Sign in <span aria-hidden>↗</span></Link>
    </header>
    <main className="launch-stage">
      <div className="launch-copy">
        <div className="kicker"><i/> Agent with you</div>
        <h1>Your car.<br/>Your <em>advocate.</em></h1>
        <p>Talk through your shortlist, check a dealer’s quote or get help with a car you already own.</p>
        <div className="launch-actions">
          <Link className="solid-pill" href="/assistant"><VoiceIcon/>Talk to AWY</Link>
          <Link href="/login?mode=register">Create account <span aria-hidden>↗</span></Link>
        </div>
      </div>
      <div className="planet"><Orbit/></div>
    </main>
    <footer>
      <span>English &nbsp; / &nbsp; മലയാളം</span>
      <Link href="/assistant?tab=settings">Privacy &amp; settings</Link>
      <Link href="/staff">Dealerships ↗</Link>
    </footer>
  </div>;
}
