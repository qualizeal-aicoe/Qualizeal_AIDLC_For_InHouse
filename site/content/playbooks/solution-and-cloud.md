# A whole solution, and the cloud

`qz build solution` puts an agent and the knowledge service it answers from in one repository, the way a client's GenAI
solution ships, with one pipeline written out for three CI platforms. `qz cloud add` writes the files that put it on
the client's cloud; nobody at QualiZeal applies them.

## A whole solution

```sh
qz build solution crewai-a2a ../support-solution --name "Support Solution"     # any agent starter
```

<!-- include: README.md#A whole solution -->

## The client's cloud

```sh
qz cloud show azure          # or aws, gcp, kubernetes: each layer's service, the open option, the source and the date
qz cloud add aws             # in the project: OpenTofu files, a README of what a person does first, plan tests
qz cloud check               # every fact older than 90 days, by name
```

<!-- include: README.md#Your client's cloud -->

!!! warning "What a person does, and an agent never does"
    Apply. The first apply creates the secret-store entries empty and starts nothing; a person sets the values, then
    applies again, through the client's own pipeline. Production in the generated pipeline waits for a person.
