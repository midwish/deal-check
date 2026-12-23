// The same math as deals.py. A test runs both and checks that they agree.

function extraSales(discount, sensitivity, support) {
  return (1 - discount) ** sensitivity * (1 + support) - 1;
}

function borrowedSales(discount, lastWeekEffect) {
  return Math.max(0, 1 - (1 - discount) ** lastWeekEffect);
}

function profitChange(discount, margin, extra, borrowed) {
  const during = (margin - discount) * (1 + extra);
  const after = -margin * borrowed;
  return (during + after - margin) / margin;
}

function marginNeeded(discount, extra, borrowed) {
  if (extra <= borrowed) {
    return null;
  }
  const needed = (discount * (1 + extra)) / (extra - borrowed);
  return needed >= 1 ? null : needed;
}
