import "@fontsource/public-sans/400.css";
import "@fontsource/public-sans/600.css";
import "@fontsource/public-sans/700.css";
import "./globals.css";
import type { Metadata } from "next";
import { cssVariables } from "@/shared/tokens";

export const metadata: Metadata = {
  title: "Biomarker protocol engine: clinician review",
  description: "Review the engine's findings, protocol and citations case by case, and the evidence for shipping it.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head><style>{cssVariables()}</style></head>
      <body>{children}</body>
    </html>
  );
}
