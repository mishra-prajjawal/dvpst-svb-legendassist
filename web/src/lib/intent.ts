export const asksOptions = (q: string) =>
  /^(?:(?:can|could|would) you |please )?(?:(?:list|show|give|tell)(?: me)? |what (?:are|can) )?(?:(?:my|the|your|all|available) )?(?:options|choices|actions|suggestions|help|you do|i do)(?: here)?[?!. ]*$/i.test(
    q.trim()
  );
