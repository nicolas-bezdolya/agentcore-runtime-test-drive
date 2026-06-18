"""
AgentCore Runtime: Vera — Level 01 Tools
QA helper tools with local data (no AWS infra needed).

At this level Vera only *designs* test cases from a spec. She can't reach
the site yet — the browser arrives in Level 04. So we give her the spec
through this tool, the way a QA engineer reads a user story before ever
opening the app.
"""

from strands import tool

# 🔍 Spec of the app under test (saucedemo.com), described as data.
# This is what Vera reads to design test cases — she does NOT visit the site at
# this level. The richer the spec, the better she can reason about edge cases.
APP_SPEC = {
    "name": "Sauce Demo",
    "url": "https://www.saucedemo.com",
    "description": (
        "A demo e-commerce site by Sauce Labs, widely used to practice UI test "
        "automation. The user logs in, browses a fixed catalog of products, adds "
        "items to a cart, and completes a checkout. It intentionally ships "
        "several 'personas' (users) that behave differently to exercise edge cases."
    ),
    "users": {
        "standard_user": "Normal happy-path user. Everything works.",
        "locked_out_user": "Rejected at login with an error banner: 'Epic sadface: Sorry, this user has been locked out.'",
        "problem_user": "Logs in but the UI is buggy (wrong product images, broken fields).",
        "performance_glitch_user": "Logs in correctly but pages load with a noticeable delay.",
        "error_user": "Hits errors during the checkout flow.",
        "visual_user": "Used for visual-regression differences.",
    },
    "shared_password": "secret_sauce",
    "pages": {
        "login": {
            "url": "https://www.saucedemo.com/",
            "fields": ["username (text)", "password (password)"],
            "buttons": ["Login"],
            "behavior": (
                "Valid username + 'secret_sauce' logs in and redirects to the "
                "inventory page. Empty username shows 'Username is required'. "
                "Empty password shows 'Password is required'. Wrong credentials "
                "or locked_out_user show an error banner with a red 'Epic sadface' message."
            ),
        },
        "inventory": {
            "url": "https://www.saucedemo.com/inventory.html",
            "elements": [
                "list of 6 products (name, price, image)",
                "'Add to cart' / 'Remove' button per product",
                "sort dropdown (Name A-Z/Z-A, Price low-high/high-low)",
                "cart icon with item-count badge (top right)",
                "hamburger menu (Logout, Reset App State)",
            ],
            "behavior": "Reachable only after login. Adding items increments the cart badge.",
        },
        "cart": {
            "url": "https://www.saucedemo.com/cart.html",
            "elements": ["list of added items", "Checkout button", "Continue Shopping button", "Remove button per item"],
            "behavior": "Shows the items added from inventory. Checkout starts the checkout flow.",
        },
        "checkout": {
            "step_one_url": "https://www.saucedemo.com/checkout-step-one.html",
            "fields": ["First Name", "Last Name", "Zip/Postal Code"],
            "buttons": ["Continue", "Cancel"],
            "behavior": (
                "All three fields are required. Missing any shows an error like "
                "'Error: First Name is required'. Continue goes to the overview "
                "(step two) with order summary and totals; Finish completes the "
                "order and shows 'Thank you for your order!'."
            ),
        },
    },
}


@tool
def get_app_spec(page: str = "all"):
    """Get the specification of the app under test. Vera reads this to design test cases.
    :param page: Which page spec to return: 'login', 'inventory', 'cart', 'checkout', or 'all' (default: all)
    """
    if page == "all":
        spec = APP_SPEC
    else:
        page_spec = APP_SPEC["pages"].get(page)
        if not page_spec:
            available = ", ".join(APP_SPEC["pages"].keys())
            return f"No spec for page '{page}'. Available pages: {available}"
        spec = {"name": APP_SPEC["name"], "url": APP_SPEC["url"], "page": page, "details": page_spec}

    import json
    return json.dumps(spec, indent=2)
