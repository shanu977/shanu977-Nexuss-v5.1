import type { Metadata, Viewport } from "next";

export const metadata: Metadata = {
  title: "Terms of Service",
  description:
    "Nexuss Terms of Service — the rules and responsibilities that govern your use of the Nexuss AI platform, including AI outputs, developer tools, API keys, and third-party AI providers.",
  robots: "index, follow",
  openGraph: {
    title: "Terms of Service · Nexuss",
    description:
      "The terms that govern your use of Nexuss, including AI-generated content, terminal execution, screen sharing, and third-party AI providers.",
    type: "website",
    url: "https://www.nexuss.in/terms-of-service",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  interactiveWidget: "resizes-content",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#171717" },
  ],
};

export default function TermsOfServiceLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return children;
}
