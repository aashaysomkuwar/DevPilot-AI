export type Receipt = {order: string; amount: number; currency: string};

export function displayReceipt(receipt: Receipt) {
  const money = new Intl.NumberFormat("en-US", {style: "currency", currency: receipt.currency});
  return money.format(receipt.amount / 100);
}
