"use client";

import { useActionState } from "react";
import { Check, CircleHelp, LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { markNotRelevantAction, type NotRelevantState } from "./actions";

export function ChangeFeedbackButton({
  eventId,
  monitorId,
  alreadyMarked,
}: {
  eventId: string;
  monitorId: string;
  alreadyMarked: boolean;
}) {
  const action = markNotRelevantAction.bind(null, eventId, monitorId);
  const [state, formAction, pending] = useActionState<NotRelevantState, FormData>(action, null);
  const marked = alreadyMarked || state?.success === true;

  return (
    <div className="flex flex-col items-end gap-1.5">
      <form action={formAction}>
        <Button type="submit" variant={marked ? "ghost" : "outline"} disabled={marked || pending} aria-pressed={marked} className={marked ? "h-9 text-[#69806b]" : "h-9 border-[#e1e6e1] text-[#68756c] hover:border-[#d5dfd5] hover:bg-[#f5f8f3]"}>
          {pending ? <LoaderCircle className="size-4 animate-spin" /> : marked ? <Check className="size-4" /> : <CircleHelp className="size-4" />}
          {pending ? "Saving…" : marked ? "Marked not relevant" : "Not relevant"}
        </Button>
      </form>
      {state?.error && <p role="alert" className="max-w-56 text-right text-xs text-[#a14e3e]">{state.error}</p>}
    </div>
  );
}
