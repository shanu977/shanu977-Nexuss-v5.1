import type { Metadata, Viewport } from "next";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: "Nexuss Privacy Policy — how we collect, use, and protect your data when using our AI chat application.",
  robots: "index, follow",
  openGraph: {
    title: "Privacy Policy · Nexuss",
    description: "How Nexuss collects, uses, stores, and protects your personal information.",
    type: "website",
    url: "https://www.nexuss.in/privacy-policy",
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

export default function PrivacyPolicyLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return children;
}