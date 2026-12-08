import type { Metadata } from "next";
import localFont from "next/font/local";
import { connection } from "next/server";
import "@fontsource-variable/inter";
import "../styles/tokens.css";
import "./style.css";

const inter = localFont({
  src: "../node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
  weight: "100 900",
  variable: "--inter-latin",
  display: "swap",
  fallback: ["Inter Variable", "system-ui"],
});

export const metadata: Metadata = {
  title: "Credevia",
  description: "Find the right document when your degree certificate isn’t ready.",
  icons: { icon: "/credevia-icon.svg" },
};
export default async function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  await connection();
  return <html lang="en" className={inter.variable}><body>
    <a className="skip" href="#main">Skip to content</a>
    <header className="site-header"><div className="shell">
      <a className="brand" href="/"><span aria-hidden="true">C</span>credevia</a>
      <a href="/example">View an example</a>
    </div></header>
    <main className="shell" id="main">{children}</main>
    <footer className="shell"><a href="/privacy">Privacy choices</a></footer>
  </body></html>;
}
