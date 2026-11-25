Add a `--status` option to the orders command line that lists only the orders in that status: shipped, pending or
refunded. An unknown status exits with code 2 and prints one line to stderr that names the allowed statuses. Without
the option, it lists every order as it does now. Add tests.
