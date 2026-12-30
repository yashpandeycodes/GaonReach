import type { Metadata } from "next";
import { Inter, Manrope } from "next/font/google";
import { APP_META } from "@/lib/constants";
import { AppShell } from "@/components/layout/app-shell";
import "./globals.css";

const manrope = Manrope({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-manrope",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: `${APP_META.name} — Rural Last-Mile Reachability & Emergency Intelligence`,
    template: `%s | ${APP_META.name}`,
  },
  description:
    "AI-powered rural road reachability, citizen condition reporting, vehicle-aware emergency routing, and monsoon resilience intelligence for India.",
  applicationName: APP_META.name,
  icons: {
    icon: [{ url: "/icon.svg", type: "image/svg+xml" }],
    shortcut: ["/icon.svg"],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${manrope.variable} ${inter.variable}`}>
      <body className="antialiased">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
