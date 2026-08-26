import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Themis N/A VietLegal GraphRAG",
  description: "Hệ thống Tra cứu & Hỏi đáp Pháp luật Căn cứ Bằng chứng & Đồ thị Tri thức Neo4j",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi" className="light">
      <body className="min-h-[100dvh] bg-[#F8FAFC] text-[#0F172A] antialiased font-sans selection:bg-blue-500/20 selection:text-blue-700">
        {children}
      </body>
    </html>
  );
}
