import "server-only";

import { getAllBills } from "@mirai-gikai/data";
import { filterBillsByPublishedPeriod } from "./get-bills-in-period";

export async function getExistingBillNumbers(options?: {
  startDate: string;
  endDate: string;
}): Promise<string[]> {
  const all = await getAllBills();
  const bills = options
    ? filterBillsByPublishedPeriod(all, options.startDate, options.endDate)
    : all.filter((b) => b.bill_number !== "");
  return bills.map((b) => b.bill_number);
}
