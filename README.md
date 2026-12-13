# Computer Parts Store

A small online store for computer parts. A Flask server with an SQLite
database provides the product API, and plain HTML pages provide the shop,
the cart and a manager page. Checkout uses PayPal in sandbox (test) mode.

Built and run on an Android phone using Termux.

## Features

- Product list for customers (products.html)
- Manager page to add, edit and delete products (New.html)
- Shopping cart with item totals, remove and clear cart (cart.html)
- PayPal checkout: the server creates the order and captures the payment
- Product data stored in SQLite

## API routes (server.py)

| Method | Route | Purpose |
|--------|-------|---------|
| GET | /api/products | List products |
| POST | /api/products | Add a product |
| PUT | /api/products/ID | Update a product |
| DELETE | /api/products/ID | Delete a product |
| POST | /api/paypal/create-order | Create a PayPal order from the cart |
| POST | /api/paypal/capture-order/ORDER_ID | Capture the approved payment |

## Run it

    pip install flask requests
    export PAYPAL_CLIENT_ID="your sandbox client id"
    export PAYPAL_SECRET="your sandbox secret"
    python server.py

Then open products.html in a browser. In cart.html, replace the PayPal
client ID in the script tag with your own sandbox client ID.

The PayPal secret is read from environment variables and is never stored in
the code. The server uses PayPal's sandbox, so no real money is moved.

## Limits

- Runs locally; no user accounts or order history yet
