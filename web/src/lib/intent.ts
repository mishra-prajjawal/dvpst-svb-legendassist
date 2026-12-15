export const asksOptions = (q: string) =>
  /^(?:(?:can|could|would) you |please )?(?:(?:list|show|give|tell)(?: me)? |what (?:are|can) )?(?:(?:my|the|your|all|available) )?(?:options|choices|actions|suggestions|help|you do|i do)(?: here)?[?!. ]*$/i.test(
    q.trim()
  );

// Generic conversation never implies consent to surface personal listings.
export function localIntent(q: string, ngo: boolean): string {
  if (asksOptions(q)) return "options";
  if (
    /^(?:hi|hello|hey|hiya|good (?:morning|afternoon|evening))(?:[ ,]+(?:there|world|foodassist))?[!?. 👋]*$/iu.test(
      q.trim()
    )
  )
    return "greeting";
  if (/^(?:thanks|thank you|thx)[!. ]*$/i.test(q.trim())) return "thanks";
  if (/\b(history|past donations|past pickups)\b/i.test(q)) return "history";
  if (/\bimpact\b/i.test(q)) return "impact";
  if (ngo) {
    if (/\bcapacity\b/i.test(q)) return "capacity";
    if (/\b(claims?|collect|collected|picked up)\b/i.test(q)) return "claims";
    if (/\b(available|pickups?|feed|recommend|listings?|find food)\b/i.test(q)) return "available";
  } else {
    if (/\b(repeat|same as last)\b/i.test(q)) return "repeat";
    if (/\b(donate|post|share|servings?|portions?|meals?|kg|pack(?:et)?s?)\b/i.test(q)) return "post";
    if (/\b(listings?|my donations|active donations|claims?)\b/i.test(q)) return "listings";
  }
  return "help";
}
