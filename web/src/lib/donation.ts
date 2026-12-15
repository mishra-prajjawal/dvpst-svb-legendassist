const months = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

export type MonthHint = {
  year: number;
  month: number;
  day: string;
  time: string;
};

export function monthLabel(hint: MonthHint) {
  return months[hint.month - 1] + " " + hint.year;
}

export function daysInMonth(hint: MonthHint) {
  return new Date(hint.year, hint.month, 0).getDate();
}

// A month on the packet does not specify a day or a pickup time. Never turn
// "Jan 2027" into midnight on the first (or last) day of the month.
export function expiryTime(hint: MonthHint) {
  if (!hint.day || !hint.time) return "";
  const [hour, minute] = hint.time.split(":").map(Number);
  const date = new Date(hint.year, hint.month - 1, +hint.day, hour, minute);
  // Reject rollover dates and local times skipped by a daylight-saving change.
  if (
    date.getMonth() !== hint.month - 1 ||
    date.getDate() !== +hint.day ||
    date.getHours() !== hour ||
    date.getMinutes() !== minute
  )
    return "";
  return String(date.getTime());
}

export function donationDetails(message: string, food = { title: "", qty: "" }) {
  const text = message.trim().replace(/\s+/g, " ");
  const expiry =
    /\b(?:near(?:ing)? )?(?:expir(?:y|ation|es?|ing)|best[ -]before|use[ -]by)(?: date)?[ :,]*(?:(?:in|on|is) )?(?:(\d{1,2}) )?([a-z]+)\.? (\d{4})[.!]?$/i.exec(
      text
    );
  let hint: MonthHint | undefined;
  if (expiry) {
    const name = expiry[2].toLowerCase().replace(/^sept$/, "sep");
    const month =
      months.findIndex((m) => m.toLowerCase() === name || m.toLowerCase().slice(0, 3) === name) + 1;
    if (month) {
      hint = { year: +expiry[3], month, day: "", time: "" };
      if (+expiry[1] > 0 && +expiry[1] <= daysInMonth(hint)) hint.day = String(+expiry[1]);
    }
  }
  const description = hint ? text.slice(0, expiry!.index).replace(/[,; -]+$/, "") : text;
  const amount = description.match(/\b(\d+)\s*(servings?|kg|pack(?:et)?s?|portions?|meals?)\b/i);
  const title = amount
    ? description
        .replace(amount[0], "")
        .trim()
        .replace(/^(?:(?:donate|post|share)\s+)?(?:of\s+)?/i, "")
        .trim()
    : "";
  return {
    title: food.title || title,
    qty: food.qty || (amount ? amount[1] + " " + amount[2] : ""),
    hint,
  };
}
