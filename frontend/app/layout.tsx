import { GeistSans } from "geist/font/sans";
import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "../components/AuthProvider";

export const metadata: Metadata = {
  title: "AWY — Agent With You | With you, beyond the purchase.",
  description:
    "AWY (Agent With You) is a voice-first, self-improving automotive customer advocacy platform covering vehicle discovery, on-road EMI planning, test drives, ownership maintenance, warranty guidance, and complaint resolution.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={GeistSans.variable + " h-full antialiased"}>
      <body className="min-h-full flex flex-col bg-white text-black font-sans">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
