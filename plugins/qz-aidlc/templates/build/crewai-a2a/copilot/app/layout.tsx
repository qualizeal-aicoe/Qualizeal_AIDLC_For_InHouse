import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@copilotkit/react-core/v2/styles.css";
import "./desk.css";

export const metadata: Metadata = { title: "Refund Desk", description: "Ask the Refund Desk, and answer the refunds that wait." };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
