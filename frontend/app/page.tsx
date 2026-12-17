import Link from "next/link";
import { AwyLogoMark, VoiceIcon, CarIcon, CheckIcon, ShieldIcon } from "../components/AwyIcons";

export default function HomePage() {
  const workflows = [
    {
      title: "Vehicle Discovery",
      description:
        "Talk through your daily travel, preferences and budget with AWY, one question at a time.",
      icon: CarIcon,
    },
    {
      title: "On-Road Price & EMI",
      description:
        "Calculate deterministic state-wise road tax, insurance, registration charges, and reducing-balance monthly EMIs directly on the backend.",
      icon: CheckIcon,
    },
    {
      title: "Test Drives & Ownership Support",
      description:
        "Coordinate consented test drives, track vehicle service intervals and warranties, request service slots, and resolve dealership complaints.",
      icon: VoiceIcon,
    },
  ];

  const dealershipBenefits = [
    {
      title: "Structured Lead Capture",
      detail:
        "Captures buyer budget, vehicle interest, financing intent, and contact consent only when customers choose to share details.",
    },
    {
      title: "Staff-Confirmed Appointments",
      detail:
        "Customer test drive submissions start in pending/requested state so sales advisors confirm real showroom availability.",
    },
    {
      title: "Dealership Operations",
      detail:
        "Authenticated dealership staff manage lead stages, follow-up queues, evaluation benchmarks, and prompt governance.",
    },
  ];

  const privacyPrinciples = [
    "Explicit consent before persisting customer preferences across visits.",
    "One-click preference export, editing, consent withdrawal, and deletion.",
    "No unconfirmed test drives or simulated notifications sent to buyers.",
    "Separate role-authenticated staff workspace protected by signed tokens.",
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-3.5 sm:px-8">
          <Link href="/" className="flex items-center gap-3">
            <AwyLogoMark size={34} />
            <div>
              <span className="block text-sm font-bold tracking-tight text-slate-900">AWY</span>
              <span className="block text-[11px] font-medium text-slate-500">Agent With You</span>
            </div>
          </Link>

          <nav className="hidden items-center gap-6 text-xs font-medium text-slate-600 md:flex">
            <a href="#workflows" className="hover:text-slate-900">
              Workflows
            </a>
            <a href="#voice" className="hover:text-slate-900">
              Voice Discovery
            </a>
            <a href="#dealerships" className="hover:text-slate-900">
              For Dealerships
            </a>
            <a href="#privacy" className="hover:text-slate-900">
              Privacy &amp; Security
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              href="/assistant?tab=finance"
              className="hidden rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 sm:inline-flex"
            >
              Plan My Budget
            </Link>
            <Link
              href="/login"
              className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition-smooth hover:bg-slate-50"
            >
              Sign In
            </Link>
            <Link
              href="/assistant"
              className="rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-slate-800"
            >
              Talk to AWY
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="mx-auto max-w-6xl px-5 pb-16 pt-14 sm:px-8 sm:pt-20">
        <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-7 animate-awy-enter">
            <p className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3.5 py-1 text-xs font-medium text-slate-600">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-600" />
              Automotive Customer Advocacy • English &amp; മലയാളം
            </p>

            <h1 className="mt-5 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
              With you, beyond the purchase.
            </h1>

            <p className="mt-4 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
              AWY (Agent With You) advocates for buyers and owners across the full automotive
              lifecycle: personalized vehicle discovery, state-wise EMI
              planning, test drives, scheduled maintenance guidance, warranty clarity, and
              dealership resolution.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                href="/assistant"
                className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-5 py-3 text-sm font-semibold text-white shadow-xs transition hover:bg-slate-800"
              >
                <VoiceIcon className="h-4 w-4" />
                Talk to AWY
              </Link>
              <Link
                href="/assistant?tab=finance"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-800 transition hover:bg-slate-50"
              >
                <CarIcon className="h-4 w-4" />
                Plan My Budget
              </Link>
              <Link
                href="/login"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-100 px-4 py-3 text-sm font-semibold text-slate-700 transition-smooth hover:bg-slate-200/70"
              >
                Sign In with Google
              </Link>
              <Link
                href="/staff"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 transition-smooth hover:bg-slate-50"
              >
                For Dealerships
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5 animate-awy-enter" style={{ animationDelay: "90ms" }}>
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition-smooth hover:shadow-md">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                How Buyers Use AWY
              </p>
              <ol className="mt-4 space-y-4 text-sm text-slate-700">
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                    1
                  </span>
                  <div>
                    <p className="font-semibold text-slate-900">Describe your driving needs</p>
                    <p className="text-xs text-slate-500">
                      Speak or type budget, seating, fuel preference, or daily commute in English or
                      Malayalam.
                    </p>
                  </div>
                </li>
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                    2
                  </span>
                  <div>
                    <p className="font-semibold text-slate-900">Review grounded recommendations</p>
                    <p className="text-xs text-slate-500">
                      Plan your budget with road tax and
                      EMI schedules.
                    </p>
                  </div>
                </li>
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                    3
                  </span>
                  <div>
                    <p className="font-semibold text-slate-900">Request a test drive with consent</p>
                    <p className="text-xs text-slate-500">
                      Submit a preferred slot directly to the dealership queue or speak with a human
                      advisor.
                    </p>
                  </div>
                </li>
              </ol>
            </div>
          </div>
        </div>
      </section>

      {/* Supported Automotive Workflows */}
      <section id="workflows" className="border-t border-slate-200 bg-white py-16">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Supported Automotive Workflows
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Focused on every stage from vehicle discovery to test drive
            </h2>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {workflows.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 transition-smooth hover:-translate-y-0.5 hover:border-slate-300 hover:bg-white hover:shadow-sm"
                >
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-white">
                    <Icon className="h-4 w-4" />
                  </div>
                  <h3 className="mt-4 text-base font-semibold text-slate-900">{item.title}</h3>
                  <p className="mt-2 text-xs leading-relaxed text-slate-600">{item.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Voice Discovery */}
      <section id="voice" className="border-t border-slate-200 bg-slate-50 py-16">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <div className="grid grid-cols-1 gap-8 rounded-2xl border border-slate-200 bg-white p-6 sm:p-10 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Voice-First Discovery
              </p>
              <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
                Natural conversation grounded in real dealership data
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-600">
                Tell AWY how you travel and what you can comfortably spend. It remembers your answers,
                works through payment options and checks estimated instalments against your monthly limit.
              </p>
              <div className="mt-6 flex flex-wrap gap-3">
                <Link
                  href="/assistant"
                  className="rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  Open Voice &amp; Chat Workspace
                </Link>
                <Link
                  href="/assistant?tab=finance"
                  className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Calculate On-Road &amp; EMI
                </Link>
              </div>
            </div>

            <div className="space-y-3 lg:col-span-5">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-semibold text-slate-800">
                  &ldquo;Find safe automatic SUVs under ₹15 lakh.&rdquo;
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  AWY remembers your budget and asks about your driving needs.
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-semibold text-slate-800">
                  &ldquo;₹15 ലക്ഷത്തിൽ താഴെയുള്ള മികച്ച ഫാമിലി കാർ ഏതാണ്?&rdquo;
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Supports Malayalam automotive queries with bilingual assistant responses.
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-semibold text-slate-800">
                  &ldquo;Calculate Kerala on-road price and 5-year EMI.&rdquo;
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Computes state-specific RTO, insurance, FASTag, and monthly loan amortization.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* For Dealerships */}
      <section id="dealerships" className="border-t border-slate-200 bg-white py-16">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                For Dealerships
              </p>
              <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
                Separate staff portal for leads, and showroom bookings
              </h2>
            </div>
            <Link
              href="/staff"
              className="rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Dealership Staff Sign In
            </Link>
          </div>

          <div className="mt-8 grid grid-cols-1 gap-5 md:grid-cols-3">
            {dealershipBenefits.map((item) => (
              <div
                key={item.title}
                className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 transition-smooth hover:-translate-y-0.5 hover:border-slate-300 hover:bg-white hover:shadow-sm"
              >
                <h3 className="text-base font-semibold text-slate-900">{item.title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-600">{item.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Privacy & Security */}
      <section id="privacy" className="border-t border-slate-200 bg-slate-50 py-16">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-10">
            <div className="flex items-center gap-2.5 text-slate-800">
              <ShieldIcon className="h-5 w-5" />
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Privacy &amp; Security Principles
              </p>
            </div>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
              Consent-first memory and transparent workflow state
            </h2>
            <ul className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {privacyPrinciples.map((principle) => (
                <li
                  key={principle}
                  className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700"
                >
                  <CheckIcon className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
                  <span>{principle}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white py-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 text-xs text-slate-500 sm:px-8">
          <p>AWY — Agent With You • Automotive Sales &amp; Dealership AI Platform</p>
          <div className="flex items-center gap-4">
            <Link href="/assistant" className="hover:text-slate-800">
              Customer Assistant
            </Link>
            <Link href="/assistant?tab=finance" className="hover:text-slate-800">
              Plan My Budget
            </Link>
            <Link href="/staff" className="hover:text-slate-800">
              Dealership Staff
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
