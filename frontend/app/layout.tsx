import type { Metadata } from 'next';
import './globals.css';
export const metadata: Metadata = { title: 'DOCUMIND AI — Grounded Document Intelligence', description: 'Ask your documents. Get evidence-based answers.' };
export default function RootLayout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body>{children}</body></html>;
}
