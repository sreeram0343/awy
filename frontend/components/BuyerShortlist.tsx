export interface CarOption {
  name: string;
  variant: string;
  price: number;
  headroom: number;
  source: string;
  check: string;
}

const money = (value: number) => "₹" + (value / 100000).toFixed(2) + " lakh";

export function BuyerShortlist({ cars, ask }: { cars: CarOption[]; ask?: (prompt: string) => void }) {
  return (
    <section aria-label="Your shortlist" className="mt-4 border-t border-slate-200 pt-3">
      <h3 className="text-xs font-semibold text-slate-600">Petrol · Kochi / Ernakulam on-road estimates</h3>
      <div className="mt-2 grid gap-2 sm:grid-cols-2">
        {cars.map(car => (
          <article key={car.name} className="rounded-xl border border-indigo-100 bg-slate-50 p-3">
            <h4 className="font-semibold text-slate-950">{car.name}</h4>
            <p className="text-xs text-slate-600">{car.variant}</p>
            <p className="mt-2 text-lg font-bold text-indigo-700">{money(car.price)}</p>
            <p className="text-xs text-emerald-800">{money(car.headroom)} below your limit</p>
            <p className="my-2 text-xs leading-5 text-slate-700">{car.check}</p>
            {/^https:\/\/www\.(autocarindia|carwale)\.com\//.test(car.source) && (
              <a href={car.source} target="_blank" rel="noreferrer" className="text-xs font-medium text-indigo-700 underline">Check price source ↗</a>
            )}
          </article>
        ))}
      </div>
      <p className="mt-2 text-xs text-slate-500">December 2026 reference prices. Confirm local charges and availability before booking.</p>
      {ask && <div className="mt-3 flex flex-wrap gap-2">
        {[...(cars.length > 1 ? ["Compare them"] : []), "Too expensive", "Dealer checklist"].map(label =>
          <button type="button" key={label} onClick={() => ask(label)}
            className="rounded-lg border border-indigo-200 px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-50">{label}</button>)}
      </div>}
    </section>
  );
}
