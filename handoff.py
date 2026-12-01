"""Source-checkout entry point for the Forkgloss interpreter."""
from forkgloss import (
    MAX, NAME, PART, VERSIONS, audit, cli, distinguish, evaluate, expression,
    main, named, nat, require, select, shape, text, validate, validate_inputs, witness,
)


if __name__ == "__main__":
    cli()
