
from ..session import User

# ================================================================ ⓘ HINTS  (key -> (who, text))
HINTS = {
    # ---- on every page
    "nav": ("all", "Lime number = something to do. Red number = a problem to check. No number = nothing waiting."),

    # ---- Today's check
    "today.date": ("all", "‹ › move one day back or forward. Pick any date to see that day’s orders."),
    "today.margin": ("money", "What is left after paying for the goods (selling price − buying price). Not profit: transport and incentives are not taken off."),
    "today.issues": ("all", "Things in the records that need fixing: missing payments, payment differences, missing or shared phone numbers, negative stock. Hover the card to see each count."),
    "today.driver": ("admin", "Tap a rider’s name to give the order to someone else."),
    "today.qty": ("editor", "‹ › change how many. ‹ stops at 1: to remove an item, use the bin."),
    "today.delivery": ("all", "Where the order is: Preparing → Out for delivery → Delivered. Admins tap the pill to change it."),
    "today.payment": ("all", "Not recorded = no amount entered yet (it may still be paid). Short or Over = the amount differs from what is due."),
    "today.grey": ("all", "A light grey row is another item in the same order as the row above."),

    # ---- Orders
    "orders.tabs": ("all", "Each number counts the orders that match your driver, dates and search."),
    "orders.issues": ("all", "Delivered orders with no amount recorded, or paid short or over. Discounts are left out."),
    "orders.row": ("all", "Tap an order to open it. People who enter data can record payments there."),
    "orders.payment": ("all", "Not recorded = no amount entered yet. Short / Over = the amount differs from what is due. Before 5 Nov = early orders, not checked."),

    # ---- Statistics
    "stats.period": ("all", "Pick Day, Week, Month, Year, All time or your own dates. ‹ › step back and forward."),
    "stats.trend": ("all", "↗ / ↘ compare with the same length of time just before. Example: this week vs last week."),
    "stats.chart": ("all", "Hover or tap a point to see its value. A dashed end means that week or month is not over yet."),
    "stats.units": ("all", "Dark bars = the 2 best sellers in this period. Grey = the rest. Longer bar = more units sold."),
    "stats.issues": ("all", "Records that need fixing in this period. Hover the card to see each kind."),
    "stats.strip": ("all", "Paid = money recorded as received. Items per order = average number of different items."),
    "stats.riders": ("all", "Longer bar = more orders. Cancelled orders are left out."),
    "stats.margin": ("money", "Money left after paying for the goods sold. Not profit: transport, incentives, airtime and printing are not taken off."),

    # ---- Stock
    "stock.negative": ("all", "Items where more is promised or sold than we have. Buy more or check the count."),
    "stock.reorder": ("all", "Items whose ‘Available to sell’ is at or below their ‘Reorder at’ number."),
    "stock.awaiting": ("all", "Items that are in orders not handed over yet."),
    "stock.available": ("all", "In stock minus what is promised to orders not delivered yet. This is what you can still sell."),
    "stock.reorder_at": ("all", "When ‘Available to sell’ drops to this number, the item turns yellow. Admins tap the number to change it."),
    "stock.see": ("all", "Half bars and pieces are cut from the 1 kg bar, so they are counted with it."),
    "stock.entries": ("editor", "Purchases and corrections, newest first. Undo one entered by mistake; nothing is deleted, it is marked as undone."),

    # ---- Prices
    "prices.margin_card": ("money", "Margin on everything delivered in the pilot so far, as a share of sales."),
    "prices.bar": ("money", "The whole bar is the selling price. Dark = what we pay for it. Lime = what we keep."),
    "prices.notes": ("all", "Small notes under an item: red = Stock shows a negative balance, orange = in stock but none sold, blue = a new price is already scheduled."),
    "prices.change": ("admin", "A new price starts at 00:00 on the date you pick. Orders already placed keep the price they were sold at."),
    "prices.charts": ("money", "Grey rows are items not sold in the pilot yet. Bar soap half bar and piece show 100% because they are cut from the 1 kg bar."),

    # ---- Riders
    "riders.period": ("all", "Every number on the page follows this period."),
    "riders.bars": ("all", "Orders per day, week or month. Lime = still running (today, this week…). Dashed = still to come."),
    "riders.customers": ("all", "Customers = different phone numbers. Come back = of those, how many ordered on 2 or more different days."),
    "riders.incentive": ("all", "How riders are rewarded is not decided yet. It will show here once it is."),
    "riders.grid": ("all", "Darker cell = more orders. The lime-outlined column is still running."),
    "riders.waiting": ("all", "Orders that have no rider. Tap one to open it in Today’s check and pick a rider."),
    "riders.routes": ("all", "A route is a set of milk points one rider covers. When a new rider takes over, pick a ‘From’ date: earlier days keep the rider they had."),

    # ---- Customers
    "customers.tabs": ("all", "Each number counts the customers that match your search. Owes money = delivered orders paid short or not recorded (discounts left out)."),
    "customers.spent": ("all", "Spent = delivered orders with an M-Pesa code. Paid (in the panel) = money recorded as received."),
    "customers.tags": ("all", "Up to two tags per customer; open a customer to see them all. Tap ‘What does this mean?’ for each tag."),
    "customers.check": ("editor", "Two or more customers use this phone number. Decide: Same person (one farmer with two IDs) or Shared phone (different people). Nothing is merged; the choice is logged."),
    "customers.milk_point": ("editor", "Where the customer collects milk. Milk points and routes are set up on the Riders page by an admin."),
}


# ================================================================ "WHAT DOES THIS MEAN?" PANEL
# sample: a small HTML example drawn with the page's own styles (static, written here, safe to show)
_EVERY_PAGE = [
    ("all", '<span class="count todo">6</span>', "Lime number in the menu", "Something to do, e.g. today’s orders not delivered yet."),
    ("all", '<span class="count alert">3</span>', "Red number in the menu", "A problem to check, e.g. payment issues or negative stock."),
    ("all", '<span class="hint-dot static">i</span>', "ⓘ", "Hover or tap for a short explanation."),
]

LEGEND = {
    "today": [
        ("all", '<span class="pill yellow">Preparing</span>', "Preparing", "Being packed; not on the route yet."),
        ("all", '<span class="pill blue">Out for delivery</span>', "Out for delivery", "With the rider, on the route."),
        ("all", '<span class="pill green">Delivered</span>', "Delivered", "Handed to the customer."),
        ("all", '<span class="pill red">Issue</span>', "Issue", "Could not be delivered; needs a follow-up."),
        ("all", '<span class="pill gray">Cancelled</span>', "Cancelled", "Will not be delivered. Not counted in totals."),
        ("all", '<span class="pill red">Not recorded</span>', "Not recorded", "No amount entered yet. It may still have been paid."),
        ("all", '<span class="pill yellow">Short 40</span>', "Short / Over", "The amount received differs from what is due."),
        ("all", '<span class="pill green">Paid</span>', "Paid", "The amount received matches what is due."),
        ("all", '<span class="row-sample">Felix Lekishon</span>', "Light grey row", "Another item of the same order as the row above."),
        ("editor", '<span class="step-sample">‹</span>', "Faded ‹ arrow", "Quantity is already 1. Use the bin to remove the item."),
        ("all", '<span class="row-sample target">ORD-1805</span>', "Yellow outline", "The order you opened from another page (e.g. Riders)."),
    ],
    "orders": [
        ("all", '<span class="tab-sample">Payment issues <span class="tab-count">3</span></span>', "Tab numbers", "How many orders match, using your driver, dates and search."),
        ("all", '<span class="pill red">Not recorded</span>', "Not recorded", "No amount entered yet. Blank is not the same as unpaid."),
        ("all", '<span class="pill yellow">Short 40</span>', "Short / Over", "Paid less or more than due. Short ones need ‘Still owed’ or ‘Discount’."),
        ("all", '<span class="pill gray">Before 5 Nov</span>', "Before 5 Nov", "Early orders; payment differences are not checked."),
        ("all", '<span class="pill yellow">Preparing</span>', "Delivery pills", "Same colours as Today’s check."),
        ("editor", '<span class="chev-sample">⌄</span>', "Arrow at the end of a row", "Opens the order to record payment or change it."),
    ],
    "stats": [
        ("all", '<span class="trend up">↗ 12%</span>', "Blue ↗", "Up compared with the same length of time just before."),
        ("all", '<span class="trend down">↘ 8%</span>', "Red ↘", "Down compared with the same length of time just before."),
        ("all", '<span class="line-sample dashed"></span>', "Dashed line end", "That week or month is not over yet."),
        ("all", '<span class="bar-sample dark"></span>', "Dark bar", "One of the 2 best sellers in this period."),
        ("all", '<span class="bar-sample grey"></span>', "Grey bar", "Every other item that sold."),
        ("all", '<span class="issue-sample">27</span>', "Red number on Issue Reported", "Records that need fixing. Hover the card to see each kind."),
    ],
    "stock": [
        ("all", '<span class="row-sample short">-5</span>', "Pink row, red numbers", "Negative balance: more promised or sold than we have."),
        ("all", '<span class="pill red">Negative balance</span>', "Negative balance", "Buy more, or check the count."),
        ("all", '<span class="pill yellow">Reorder</span>', "Reorder", "Available to sell is at or below its ‘Reorder at’ number."),
        ("all", '<span class="pill green">In stock</span>', "In stock", "Enough to sell."),
        ("all", '<span class="pill gray">Not stocked</span>', "Not stocked", "Never bought yet."),
        ("all", '<span class="pill gray">See 1 kg bar</span>', "See 1 kg bar", "Half bars and pieces are counted with the whole bar."),
        ("admin", '<span class="reorder-sample">3</span>', "‘Reorder at’ number", "Admins tap it to change it."),
    ],
    "prices": [
        ("all", '<span class="price-sample">160</span>', "Blue number", "A price in KES."),
        ("money", '<span class="split-sample"><i></i></span>', "Dark + lime bar", "Whole bar = selling price. Dark = what we pay, lime = what we keep."),
        ("all", '<span class="note-sample red">Stock tab shows -5</span>', "Red note", "Stock shows a negative balance for this item."),
        ("all", '<span class="note-sample orange">In stock, none sold</span>', "Orange note", "We have it, but it has not sold yet."),
        ("all", '<span class="note-sample blue">→ 175 from 20 Dec</span>', "Blue note", "A new price is already scheduled."),
        ("all", '<span class="pill blue">Scheduled</span>', "Scheduled", "A price that starts on a future date."),
        ("money", '<span class="bar-sample grey"></span>', "Grey chart row", "Not sold in the pilot yet."),
    ],
    "customers": [
        ("all", '<span class="pill dot red">Owes</span>', "Owes", "Has delivered orders paid short or not recorded. Discounts don’t count."),
        ("all", '<span class="pill dot yellow">To check</span>', "To check", "Shares a phone number with another customer and nobody has decided yet: Same person or Shared phone."),
        ("all", '<span class="pill dot green">Come back</span>', "Come back", "Ordered on 2 or more different days. Several orders on one day count as one visit."),
        ("all", '<span class="pill dot gray">Not a farmer</span>', "Not a farmer", "Buys from us but is not a dairy farmer. Set by hand."),
        ("all", '<span class="pill dot gray">Also a rider</span>', "Also a rider", "Their phone number is a rider’s number."),
        ("all", '<span class="pill dot gray">Shared phone</span>', "Shared phone", "Another customer uses the same number."),
        ("all", '<span class="pill dot gray">No phone</span>', "No phone", "No number yet. Left out of the Customers count on Statistics until we have one."),
        ("all", '<span class="row-sample target">FRM-014</span>', "Highlighted row", "The customer open in the side panel."),
    ],
    "riders": [
        ("all", '<span class="chip">9 delivered</span>', "Grey chips", "Delivered, cancelled and phone orders in the period."),
        ("all", '<span class="mb-sample"></span>', "Grey bar", "Orders in that day, week or month."),
        ("all", '<span class="mb-sample running"></span>', "Lime bar", "Still running (today, this week…)."),
        ("all", '<span class="mb-sample future"></span>', "Dashed bar", "Still to come."),
        ("all", '<span class="cell-box l3">3</span>', "Darker cell", "More orders in that period."),
        ("all", '<span class="pill gray">Retired</span>', "Retired", "No new orders; past orders stay."),
    ],
    
}


# ================================================================ GUIDED TOURS
# target = the data-tour name on the page. Steps whose target is missing or hidden are skipped.
TOURS = {
    "today": [
        ("all", "nav", "The menu", "Every page is here. Lime numbers are things to do, red numbers are problems to check."),
        ("all", "date", "Pick a day", "‹ › move one day. Pick any date to see that day’s orders."),
        ("all", "cards", "The day at a glance", "Orders, money and issues for the day you picked."),
        ("admin", "driver", "Change the rider", "Tap a rider’s name to give the order to someone else."),
        ("editor", "qty", "Change the quantity", "‹ › add or take away one."),
        ("all", "delivery", "Delivery status", "Where the order is. Admins tap it to change it."),
        ("all", "payment", "Payment status", "Not recorded, Short, Over or Paid. People who enter data tap it to record a payment."),
        ("editor", "bin", "Remove an order", "Hidden, not lost: you can undo it right after."),
        ("editor", "add", "Add an order", "Pick the rider, customer and items. Prices come from the price list for that day."),
    ],
    "orders": [
        ("all", "tabs", "Filter by status", "Each number counts the orders that match your other filters."),
        ("all", "filters", "Driver and dates", "Show one rider’s orders, or other dates. Opens on this week."),
        ("all", "row", "Open an order", "Tap a row to see it in full."),
        ("editor", "row", "Record a payment", "In the open order: amount received, M-Pesa code and who paid. A short payment needs ‘Still owed’ or ‘Discount’."),
        ("admin", "export", "Download", "Saves the orders you see (all pages) as a spreadsheet, with full phone numbers."),
    ],
    "stats": [
        ("all", "period", "Pick a period", "Day, Week, Month, Year, All time or your own dates."),
        ("all", "chart", "Sales over time", "Switch between Sales, Margin and Orders. ↗ ↘ compare with the period just before."),
        ("all", "side", "Key numbers","Average margin, orders, customers (different phone numbers) and issues for the period." ),
        ("all", "units", "What sold", "Dark bars are the 2 best sellers. Items not sold are listed underneath."),
        ("all", "riders", "Riders", "Orders and sales per rider."),
    ],
    "stock": [
        ("all", "cards", "What needs attention", "Negative balances, items to reorder, and items waiting to be delivered."),
        ("all", "table", "Stock by item", "Problems come first. ‘Available to sell’ = in stock minus what is promised."),
        ("admin", "actions", "Buy or correct", "Record a purchase (with what you paid) or adjust after a count."),
        ("editor", "entries", "Undo a mistake", "Recent purchases and corrections. Undo marks one as undone; nothing is deleted."),
    ],
    "prices": [
        ("money", "cards", "Margin at a glance", "The pilot’s margin, the item that earns most, and the thinnest margin."),
        ("all", "list", "Today’s prices", "Sort by group, margin or price. Notes under items flag stock or a scheduled change."),
        ("admin", "change", "Change a price", "See the new margin as you type. It starts on the date you pick; past orders keep their price."),
        ("money", "charts", "Compare items", "What each unit leaves, and how much of each price is cost."),
        ("all", "log", "Price history", "Every change, who made it and why."),
    ],
    "riders": [
        ("all", "period", "Pick a period", "Every number on the page follows it."),
        ("all", "card", "One card per rider", "Orders, how they went, and who came back."),
        ("all", "bars", "Orders over time", "Lime = still running. Dashed = still to come."),
        ("admin", "menu", "Edit or retire", "Change a name or phone, or retire a rider. Their past orders stay."),
        ("all", "grid", "Everyone side by side", "Darker cells = more orders."),
        ("all", "routes", "Routes", "Each route, its rider since when, and its milk points."),
        ("admin", "route", "Change a route", "Give it a new rider from a date, add a milk point, or remove it."),
    ],
    "customers": [
        ("all", "tabs", "Lists", "All, Come back, Owes money, To check and Not a farmer. The numbers follow your search."),
        ("all", "search", "Find a customer", "By name, ID, milk point, route or rider."),
        ("all", "row", "Open a customer", "Tap a row to see their orders and details on the right."),
        ("all", "panel", "The customer", "Orders, spent and paid, every order with its payment, and the note."),
        ("editor", "check", "Same phone", "When customers share a number, decide Same person or Shared phone. Nothing is merged."),
    ],
}


def _sees(user: User, who: str) -> bool:
    """Should this person see this piece of help?"""
    return (who == "all" or (who == "editor" and user.is_editor) or (who == "admin" and user.is_admin)
            or (who == "money" and user.can_see_money))


def hint_text(key: str, user: User) -> str:
    """The ⓘ text for one cue, or '' when this person shouldn't see it."""
    who, text = HINTS.get(key, ("all", ""))
    return text if _sees(user, who) else ""


def help_for(page: str, user: User) -> dict:
    """The panel entries and tour steps for one page, for this person."""
    return {
        "legend": [{"sample": s, "label": l, "text": t} for w, s, l, t in LEGEND.get(page, []) if _sees(user, w)],
        "every_page": [{"sample": s, "label": l, "text": t} for w, s, l, t in _EVERY_PAGE if _sees(user, w)],
        "tour": [{"target": tg, "title": ti, "text": tx} for w, tg, ti, tx in TOURS.get(page, []) if _sees(user, w)],
    }