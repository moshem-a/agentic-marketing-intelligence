import type { Metadata } from "next";
import { PresentationDeck } from "@/components/PresentationDeck";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "System Architecture Deck | Agentic Marketing Intelligence",
  description:
    "Interactive system architecture presentation with With Speaker Notes and Clean Presentation modes for the Agentic Marketing Intelligence Platform.",
};

export default function PresentationPage() {
  return <PresentationDeck />;
}
