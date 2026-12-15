"use client";

import React, { useState, useId, useEffect } from "react";
import type { Vehicle } from "../lib/vehicle";
import { API_V1_BASE } from "../lib/api";

interface FinanceCalculatorProps {
  selectedVehicle: Vehicle | null;
  language: "en" | "ml";
  onLeadCreated?: () => void;
}

interface OnRoadResult {
  rto_tax_amount?: number;
  insurance_amount?: number;
  fastag_and_charges?: number;
  total_on_road_price: number;
  rule_version?: string;
}

interface EMIResult {
  monthly_emi: number;
  loan_principal: number;
  total_interest: number;
  total_repayment: number;
}

export const FinanceCalculator: React.FC<FinanceCalculatorProps> = ({
  selectedVehicle,
  language,
  onLeadCreated,
}) => {
  const [exShowroomPrice, setExShowroomPrice] = useState<number>(
    selectedVehicle?.ex_showroom_price || 1349000
  );
  const [vehicleName, setVehicleName] = useState<string>(
    selectedVehicle ? `${selectedVehicle.make} ${selectedVehicle.model} ${selectedVehicle.variant}` : "Tata Nexon Fearless Plus S"
  );
  const [stateCode, setStateCode] = useState<string>("KL");
  const [downPaymentPercent, setDownPaymentPercent] = useState<number>(20);
  const [tenureMonths, setTenureMonths] = useState<number>(60);
  const [interestRateAnnual, setInterestRateAnnual] = useState<number>(9.5);

  const [onRoadData, setOnRoadData] = useState<OnRoadResult | null>(null);
  const [emiData, setEmiData] = useState<EMIResult | null>(null);
  const [calcLoading, setCalcLoading] = useState<boolean>(false);
  const [calcError, setCalcError] = useState<string | null>(null);

  // Lead Dispatch Modal state
  const [showLeadModal, setShowLeadModal] = useState<boolean>(false);
  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [customerEmail, setCustomerEmail] = useState("");
  const [consentGiven, setConsentGiven] = useState(false);
  const [submittingLead, setSubmittingLead] = useState(false);
  const [leadSuccessMsg, setLeadSuccessMsg] = useState("");
  const [leadErrorMsg, setLeadErrorMsg] = useState<string | null>(null);

  const nameInputId = useId();
  const phoneInputId = useId();
  const emailInputId = useId();
  const consentCheckboxId = useId();

  // Sync when selectedVehicle changes
  const [previousSelection, setPreviousSelection] = useState(selectedVehicle);
  if (selectedVehicle !== previousSelection) {
    setPreviousSelection(selectedVehicle);
    if (selectedVehicle) {
      setExShowroomPrice(selectedVehicle.ex_showroom_price);
      setVehicleName(`${selectedVehicle.make} ${selectedVehicle.model} ${selectedVehicle.variant}`);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setCalcLoading(true);
      setCalcError(null);
      try {
        const category = selectedVehicle?.category === "2W" ? "2W" : "4W";
        const fuel =
          selectedVehicle?.fuel_type === "Electric"
            ? "EV"
            : selectedVehicle?.fuel_type || "Petrol";

        const onRoadRes = await fetch(`${API_V1_BASE}/calculate/on-road-price`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify({
            state_code: stateCode,
            category,
            fuel_type: fuel,
            ex_showroom_price: exShowroomPrice,
            engine_capacity_cc: selectedVehicle?.engine_capacity_cc || null,
          }),
        });
        if (!onRoadRes.ok) {
          throw new Error(`On-road price API returned ${onRoadRes.status}`);
        }
        const onRoadJson = await onRoadRes.json();
        const orData = onRoadJson.data;
        const totalOnRoad = Number(orData.total_on_road_price || exShowroomPrice);
        setOnRoadData({
          rto_tax_amount: Number(orData.rto_tax?.tax_amount ?? orData.rto_tax_amount ?? 0),
          insurance_amount: Number(orData.insurance?.total_premium ?? orData.insurance_amount ?? 0),
          fastag_and_charges: Number(orData.incidental_charges ?? orData.fastag_and_charges ?? 500),
          total_on_road_price: totalOnRoad,
          rule_version: orData.rule_version,
        });

        const emiRes = await fetch(`${API_V1_BASE}/calculate/emi`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify({
            total_price: totalOnRoad,
            down_payment_percent: downPaymentPercent,
            tenure_months: tenureMonths,
            annual_interest_rate: interestRateAnnual,
            include_schedule: false,
          }),
        });
        if (!emiRes.ok) {
          throw new Error(`EMI API returned ${emiRes.status}`);
        }
        const emiJson = await emiRes.json();
        setEmiData(emiJson.data);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setCalcError("Unable to reach backend finance calculation service.");
        }
      } finally {
        setCalcLoading(false);
      }
    }, 150);

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [exShowroomPrice, stateCode, downPaymentPercent, tenureMonths, interestRateAnnual, selectedVehicle]);

  const onRoadPrice = onRoadData?.total_on_road_price ?? exShowroomPrice;
  const rtoTax = onRoadData?.rto_tax_amount ?? 0;
  const insurance = onRoadData?.insurance_amount ?? 0;
  const handlingFastag = onRoadData?.fastag_and_charges ?? 0;
  const downPaymentAmount = Math.round((onRoadPrice * downPaymentPercent) / 100);
  const loanAmount = emiData?.loan_principal ?? Math.max(0, onRoadPrice - downPaymentAmount);
  const monthlyEmi = emiData?.monthly_emi ?? 0;
  const totalPayment = emiData?.total_repayment ?? 0;
  const totalInterest = emiData?.total_interest ?? 0;
  const principalShare = totalPayment > 0 ? (loanAmount / totalPayment) * 100 : 80;
  const interestShare = 100 - principalShare;

  const handleLeadDispatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!consentGiven) {
      setLeadErrorMsg("Please check the consent box to proceed.");
      return;
    }
    setSubmittingLead(true);
    setLeadSuccessMsg("");
    setLeadErrorMsg(null);

    try {
      const res = await fetch(`${API_V1_BASE}/leads/dispatch`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          variant_id: selectedVehicle?.id || "a1111111-1111-4111-a111-111111111111",
          user_name: customerName,
          user_email: customerEmail || "customer@example.com",
          user_phone: customerPhone,
          state_code: stateCode,
          dealership_id: "apex-kerala-01",
          computed_on_road_price: onRoadPrice,
          consent_given: true,
        }),
      });

      if (res.ok) {
        setLeadSuccessMsg(
          language === "ml"
            ? "നിങ്ങളുടെ ഫിനാൻസ് അപേക്ഷ വിജയകരമായി സമർപ്പിച്ചു. ഞങ്ങളുടെ എക്സിക്യൂട്ടീവ് ഉടൻ ബന്ധപ്പെടും."
            : "Indicative financing inquiry submitted. A dealership finance advisor will contact you shortly."
        );
        setTimeout(() => {
          setShowLeadModal(false);
          setLeadSuccessMsg("");
          if (onLeadCreated) onLeadCreated();
        }, 1800);
      } else {
        const errBody = await res.json().catch(() => ({}));
        setLeadErrorMsg(errBody?.detail || `Failed to submit application (${res.status}).`);
      }
    } catch {
      setLeadErrorMsg("Unable to reach dealership CRM backend. Please try again.");
    } finally {
      setSubmittingLead(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Title */}
      <div className="border-b border-zinc-200 pb-5">
        <h1 className="text-xl font-bold tracking-tight text-zinc-950 sm:text-2xl">
          {language === "ml" ? "ഫിനാൻസ് & EMI കാൽക്കുലേറ്റർ" : "Deterministic Reducing-Balance EMI Planner"}
        </h1>
        <p className="mt-1 text-xs text-zinc-500">
          {language === "ml"
            ? "സംസ്ഥാന നികുതികളും ബാങ്ക് ഫിനാൻസ് മാനദണ്ഡങ്ങളും അനുസരിച്ചുള്ള കൃത്യമായ കണക്കുകൂട്ടൽ"
            : "State-wise on-road pricing and verified monthly installment schedule adhering to standard banking formulas"}
        </p>
      </div>

      <div className="mt-8 grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Left Input Controls */}
        <div className="lg:col-span-7 space-y-6">
          <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs space-y-5">
            <h2 className="text-xs font-bold uppercase tracking-wider text-zinc-400">
              {language === "ml" ? "വാഹനവും വിലയും" : "Vehicle & State Configuration"}
            </h2>

            {/* Selected Vehicle Name Indicator */}
            <div>
              <label className="block text-xs font-medium text-zinc-700 mb-1">
                {language === "ml" ? "തിരഞ്ഞെടുത്ത വാഹനം" : "Vehicle Model"}
              </label>
              <input
                type="text"
                value={vehicleName}
                onChange={(e) => setVehicleName(e.target.value)}
                className="w-full rounded-md border border-zinc-200 bg-zinc-50 px-3 py-2 text-xs font-medium text-zinc-900 focus:bg-white focus:border-zinc-900 focus:outline-none"
              />
            </div>

            {/* Ex-Showroom Slider & Number */}
            <div>
              <div className="flex justify-between items-center text-xs font-medium text-zinc-700 mb-1">
                <span>{language === "ml" ? "എക്സ്-ഷോറൂം വില" : "Ex-Showroom Price"}</span>
                <span className="font-mono font-bold text-zinc-950">₹{(exShowroomPrice / 100000).toFixed(2)} Lakh</span>
              </div>
              <input
                type="range"
                min="600000"
                max="4000000"
                step="25000"
                value={exShowroomPrice}
                onChange={(e) => setExShowroomPrice(Number(e.target.value))}
                className="w-full accent-zinc-900 cursor-pointer"
              />
            </div>

            {/* Registration State */}
            <div>
              <label className="block text-xs font-medium text-zinc-700 mb-1.5">
                {language === "ml" ? "രജിസ്ട്രേഷൻ സംസ്ഥാനം (RTO നിരക്ക്)" : "Registration State (RTO Tax Rate)"}
              </label>
              <div className="grid grid-cols-4 gap-2">
                {[
                  { code: "KL", name: "Kerala (12%)" },
                  { code: "KA", name: "Karnataka (14%)" },
                  { code: "TN", name: "Tamil Nadu (11%)" },
                  { code: "MH", name: "Maharashtra (10%)" },
                ].map((st) => (
                  <button
                    key={st.code}
                    onClick={() => setStateCode(st.code)}
                    className={`rounded-md border p-2 text-center text-xs font-medium transition ${
                      stateCode === st.code
                        ? "border-zinc-900 bg-zinc-900 text-white"
                        : "border-zinc-200 bg-white text-zinc-700 hover:border-zinc-300"
                    }`}
                  >
                    {st.name}
                  </button>
                ))}
              </div>
            </div>

            {/* On-Road Breakdown preview */}
            <div className="rounded-lg border border-zinc-100 bg-zinc-50/70 p-3.5 space-y-1.5 text-xs">
              <div className="flex justify-between text-zinc-500">
                <span>Ex-Showroom Base</span>
                <span className="font-mono text-zinc-800">₹{exShowroomPrice.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between text-zinc-500">
                <span>RTO Road Tax ({stateCode})</span>
                <span className="font-mono text-zinc-800">₹{Math.round(rtoTax).toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between text-zinc-500">
                <span>Comprehensive Insurance + 3-Yr Third Party</span>
                <span className="font-mono text-zinc-800">₹{insurance.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between text-zinc-500">
                <span>Registration & Logistics</span>
                <span className="font-mono text-zinc-800">₹{handlingFastag.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between border-t border-zinc-200 pt-2 font-bold text-zinc-950">
                <span>Estimated On-Road Price ({stateCode})</span>
                <span className="font-mono">₹{onRoadPrice.toLocaleString("en-IN")}</span>
              </div>
            </div>
          </div>

          {/* Loan Parameters */}
          <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs space-y-5">
            <h2 className="text-xs font-bold uppercase tracking-wider text-zinc-400">
              {language === "ml" ? "ലോൺ നിബന്ധനകൾ" : "Loan & Financing Terms"}
            </h2>

            {/* Down Payment */}
            <div>
              <div className="flex justify-between items-center text-xs font-medium text-zinc-700 mb-1">
                <span>{language === "ml" ? "ഡൗൺപേയ്മെന്റ്" : "Down Payment"} ({downPaymentPercent}%)</span>
                <span className="font-mono font-bold text-zinc-950">₹{downPaymentAmount.toLocaleString("en-IN")}</span>
              </div>
              <input
                type="range"
                min="10"
                max="70"
                step="5"
                value={downPaymentPercent}
                onChange={(e) => setDownPaymentPercent(Number(e.target.value))}
                className="w-full accent-zinc-900 cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-zinc-400 mt-1">
                <span>Min: 10% (₹{Math.round(onRoadPrice * 0.1).toLocaleString("en-IN")})</span>
                <span>Max: 70%</span>
              </div>
            </div>

            {/* Loan Tenure */}
            <div>
              <div className="flex justify-between items-center text-xs font-medium text-zinc-700 mb-1.5">
                <span>{language === "ml" ? "ലോൺ കാലാവധി" : "Tenure"}</span>
                <span className="font-mono font-bold text-zinc-950">{tenureMonths / 12} Years ({tenureMonths} Months)</span>
              </div>
              <div className="grid grid-cols-5 gap-2">
                {[24, 36, 48, 60, 84].map((m) => (
                  <button
                    key={m}
                    onClick={() => setTenureMonths(m)}
                    className={`rounded-md border py-1.5 text-center text-xs font-medium transition ${
                      tenureMonths === m
                        ? "border-zinc-900 bg-zinc-900 text-white"
                        : "border-zinc-200 bg-white text-zinc-700 hover:border-zinc-300"
                    }`}
                  >
                    {m / 12}Y ({m}M)
                  </button>
                ))}
              </div>
            </div>

            {/* Interest Rate */}
            <div>
              <div className="flex justify-between items-center text-xs font-medium text-zinc-700 mb-1">
                <span>{language === "ml" ? "പ്രതിവർഷ പലിശ നിരക്ക്" : "Interest Rate p.a."}</span>
                <span className="font-mono font-bold text-zinc-950">{interestRateAnnual.toFixed(1)}%</span>
              </div>
              <input
                type="range"
                min="7.5"
                max="14.0"
                step="0.25"
                value={interestRateAnnual}
                onChange={(e) => setInterestRateAnnual(Number(e.target.value))}
                className="w-full accent-zinc-900 cursor-pointer"
              />
              <p className="mt-1 text-[10px] text-zinc-400">
                Indicative prime rate for PSU and private automotive banking partners
              </p>
            </div>
          </div>
        </div>

        {/* Right Summary Card */}
        <div className="lg:col-span-5 space-y-6">
          <div className="sticky top-20 rounded-xl border border-zinc-200 bg-white p-6 shadow-sm space-y-6">
            <div>
              <span className="text-[10px] font-semibold tracking-wider uppercase text-zinc-400">
                {language === "ml" ? "പ്രതിമാസ തവണ" : "Monthly Installment"}
              </span>
              <div className="mt-1 flex items-baseline space-x-1">
                <span className="text-3xl sm:text-4xl font-extrabold font-mono tracking-tight text-zinc-950">
                  ₹{monthlyEmi.toLocaleString("en-IN")}
                </span>
                <span className="text-xs text-zinc-500">/ month</span>
              </div>
              <p className="mt-1 text-[11px] text-zinc-500">
                {calcLoading
                  ? "Calculating via backend finance engine..."
                  : calcError
                  ? calcError
                  : `Indicative estimate via AWY finance engine${onRoadData?.rule_version ? ` (${onRoadData.rule_version})` : ""}`}
              </p>
            </div>

            {/* Loan Principal vs Interest Breakdown */}
            <div className="space-y-2">
              <div className="flex justify-between text-xs text-zinc-600">
                <span>Principal: ₹{loanAmount.toLocaleString("en-IN")}</span>
                <span>Interest: ₹{totalInterest.toLocaleString("en-IN")}</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-100 flex">
                <div style={{ width: `${principalShare}%` }} className="bg-zinc-900 h-full" />
                <div style={{ width: `${interestShare}%` }} className="bg-zinc-300 h-full" />
              </div>
              <div className="flex justify-between text-[10px] text-zinc-400">
                <span>{principalShare.toFixed(1)}% Loan Principal</span>
                <span>{interestShare.toFixed(1)}% Interest Cost</span>
              </div>
            </div>

            {/* Financial Summary Specs */}
            <div className="divide-y divide-zinc-100 text-xs">
              <div className="flex justify-between py-2 text-zinc-600">
                <span>Estimated On-Road Price</span>
                <span className="font-mono font-medium text-zinc-900">₹{onRoadPrice.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between py-2 text-zinc-600">
                <span>Down Payment Paid</span>
                <span className="font-mono font-medium text-zinc-900">₹{downPaymentAmount.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between py-2 text-zinc-600">
                <span>Net Loan Financed</span>
                <span className="font-mono font-medium text-zinc-900">₹{loanAmount.toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between py-2 text-zinc-600">
                <span>Total Payment ({tenureMonths} Months)</span>
                <span className="font-mono font-medium text-zinc-900">₹{totalPayment.toLocaleString("en-IN")}</span>
              </div>
            </div>

            {/* Pre-Approval Application CTA */}
            <div className="pt-2">
              <button
                onClick={() => setShowLeadModal(true)}
                className="w-full rounded-md border border-zinc-900 bg-zinc-900 py-3 text-xs font-semibold text-white shadow-xs hover:bg-zinc-800 active:scale-98 transition"
              >
                {language === "ml" ? "ലോൺ പ്രീ-അപ്രൂവലിന് അപേക്ഷിക്കുക" : "Apply for Financing Pre-Approval"}
              </button>
              <p className="mt-2 text-center text-[10px] text-zinc-400">
                DPDP Act Compliant • Zero obligation indicative application
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Pre-Approval Lead Modal */}
      {showLeadModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/40 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-xl border border-zinc-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-zinc-100 pb-3 mb-4">
              <div>
                <h3 className="text-sm font-bold text-zinc-900">
                  {language === "ml" ? "ഫിനാൻസ് പ്രീ-അപ്രൂവൽ അപേക്ഷ" : "Financing Pre-Approval Application"}
                </h3>
                <p className="text-[11px] text-zinc-500">
                  {vehicleName} • ₹{monthlyEmi.toLocaleString("en-IN")}/mo
                </p>
              </div>
              <button
                onClick={() => setShowLeadModal(false)}
                className="text-zinc-400 hover:text-zinc-600 text-sm"
              >
                ✕
              </button>
            </div>

            {leadSuccessMsg ? (
              <div className="py-6 text-center text-xs text-emerald-600 font-medium space-y-2">
                <svg className="h-8 w-8 mx-auto text-emerald-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
                <p>{leadSuccessMsg}</p>
              </div>
            ) : (
              <form onSubmit={handleLeadDispatch} className="space-y-4 text-xs">
                {leadErrorMsg && (
                  <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                    {leadErrorMsg}
                  </div>
                )}
                <div>
                  <label htmlFor={nameInputId} className="block font-medium text-zinc-700 mb-1">Full Name</label>
                  <input
                    id={nameInputId}
                    type="text"
                    required
                    value={customerName}
                    onChange={(e) => setCustomerName(e.target.value)}
                    placeholder="e.g. Rahul Nambiar"
                    className="w-full rounded-md border border-zinc-200 px-3 py-2 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label htmlFor={phoneInputId} className="block font-medium text-zinc-700 mb-1">Mobile Number</label>
                  <input
                    id={phoneInputId}
                    type="tel"
                    required
                    value={customerPhone}
                    onChange={(e) => setCustomerPhone(e.target.value)}
                    placeholder="+91 98470 12345"
                    className="w-full rounded-md border border-zinc-200 px-3 py-2 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label htmlFor={emailInputId} className="block font-medium text-zinc-700 mb-1">Email Address</label>
                  <input
                    id={emailInputId}
                    type="email"
                    value={customerEmail}
                    onChange={(e) => setCustomerEmail(e.target.value)}
                    placeholder="name@example.com"
                    className="w-full rounded-md border border-zinc-200 px-3 py-2 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>

                {/* Consent Checkbox (DPDP Act Compliance) */}
                <div className="rounded-md border border-zinc-100 bg-zinc-50 p-3">
                  <label htmlFor={consentCheckboxId} className="flex items-start space-x-2 cursor-pointer">
                    <input
                      id={consentCheckboxId}
                      type="checkbox"
                      required
                      checked={consentGiven}
                      onChange={(e) => setConsentGiven(e.target.checked)}
                      className="mt-0.5 h-3.5 w-3.5 rounded border-zinc-300 text-zinc-900 focus:ring-0 cursor-pointer"
                    />
                    <span className="text-[11px] text-zinc-600 leading-tight">
                      I consent to Apex Motors and authorized banking partners contacting me regarding vehicle finance offers in accordance with the Digital Personal Data Protection (DPDP) Act, 2023.
                    </span>
                  </label>
                </div>

                <div className="pt-2 flex space-x-2">
                  <button
                    type="button"
                    onClick={() => setShowLeadModal(false)}
                    className="flex-1 rounded-md border border-zinc-200 py-2 text-xs font-medium text-zinc-600 hover:bg-zinc-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submittingLead || !consentGiven}
                    className="flex-1 rounded-md border border-zinc-900 bg-zinc-900 py-2 text-xs font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
                  >
                    {submittingLead ? "Submitting..." : "Submit Application"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
