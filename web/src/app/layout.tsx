import type { Metadata } from "next";
import { Inter, Source_Serif_4 } from "next/font/google";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { UnofficialBanner } from "@/components/UnofficialBanner";
import "@/styles/tokens.css";

const inter = Inter({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-inter" });
const serif = Source_Serif_4({ subsets: ["latin"], weight: ["500", "600"], variable: "--font-serif4" });

export const metadata: Metadata = {
  title: { default: "Observatorio de Decretos", template: "%s · Observatorio de Decretos" },
  description: "Qué dice cada decreto de la Gaceta Oficial de Bolivia, con el texto a la vista y cada cita verificada.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" className={`${inter.variable} ${serif.variable}`}>
      <body>
        <UnofficialBanner />
        <SiteHeader />
        <main>{children}</main>
        <SiteFooter />
      </body>
    </html>
  );
}
