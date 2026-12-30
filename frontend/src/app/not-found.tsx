import Link from "next/link";
import { Compass } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

export default function NotFound() {
  return (
    <div className="py-16">
      <EmptyState
        icon={<Compass className="h-5 w-5" />}
        title="Route not found (404)"
        description="The page you requested does not exist yet in the GaonReach frontend foundation."
      />
      <div className="mt-6 flex justify-center">
        <Button asChild variant="default">
          <Link href="/dashboard">Return to Foundation</Link>
        </Button>
      </div>
    </div>
  );
}
