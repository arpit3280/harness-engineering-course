# Day 2: JSON Schemas

<div class="lesson-meta">

**Stage 3: Tools & Schemas.** Covers *JSON Schemas*.

**Time:** 35 minutes reading, 95 minutes practice.

</div>

## Where we are

The registry holds tools, and each tool has a `parameters` field you have so far taken on trust. Today you learn the small language those fields are written in, use it to rule out whole classes of mistakes, and write the code that checks what the model actually sends.

## A schema does two jobs

A JSON Schema is a JSON document that describes what another JSON document may look like. For a tool, it plays two roles at once.

**It instructs the model.** The schema is rendered into the prompt. A parameter named `order_id` with a pattern and a description tells the model what to put there far more effectively than a paragraph elsewhere would.

**It is a contract your code can enforce.** Because the schema is machine-readable, the same document that taught the model can be used to check the model's work.

Most people use the first job and skip the second. Then one day the model sends `"qty": "two"`, a Python function receives a string where it expected a number, and the conversation dies with a stack trace.

## The keywords you need

You need about ten keywords. Here they are on Sahayak's refund tool:

<!-- check: project/sahayak/tools.py -->
```python
    {"order_id": ORDER_ID,
     "sku": {"type": "string", "pattern": r"^[A-Z]{2}-\d{3}$", "description": "SKU of the item, from lookup_order."},
     "reason": {"type": "string", "enum": ["defective", "damaged_in_transit", "wrong_item", "changed_mind"],
                "description": "Why the customer is returning the item."}},
    required=["order_id", "sku", "reason"], risk="money", max_calls_per_turn=2)
```

| Keyword | Meaning | What it prevents |
| --- | --- | --- |
| `type` | `string`, `integer`, `number`, `boolean`, `array`, `object` | `"2"` where 2 was meant |
| `properties` | The named fields of an object | |
| `required` | Fields that must be present | A refund with no reason |
| `enum` | The value must be one of a fixed list | Free-text reasons: "didn't like it", "N/A", "customer upset" |
| `pattern` | A regular expression the string must match | An order ID like "1003" or "order TA-1003" |
| `minimum`, `maximum` | Numeric bounds | A quantity of 0 or -1 |
| `minLength`, `maxLength` | String length bounds | A one-word handover summary |
| `items` | The schema for each element of an array | |
| `additionalProperties: false` | No fields beyond those listed | Invented arguments such as `"priority": "high"` |
| `description` | Free text for the model | Guessing what the field is for |

Each constraint closes off a way to be wrong. `enum` is the strongest: a reason that must be one of four values cannot be misspelled, cannot be a sentence, and can be counted in a report afterwards. Whenever a parameter has a known set of valid values, make it an enum.

## Designing parameters

A few habits make schemas that models fill in correctly.

**Flat, not nested.** `{"order_id": ..., "sku": ..., "reason": ...}` is filled in more reliably than `{"order": {"id": ...}, "item": {"sku": ...}}`. Every level of nesting is a chance to misplace a field.

**No catch-all objects.** A parameter such as `"data": {"type": "object"}` or `"options": {}` gives the model no guidance and gives you nothing to validate. If you need three options, define three parameters.

**Units in names.** `amount_inr`, `timeout_seconds`, `weight_grams`. An agent that passes rupees where paise were expected is off by a factor of a hundred, and the name is the cheapest place to prevent it.

**Say where the value comes from.** "SKU of the item, from lookup_order" tells the model which earlier result to copy from. Models invent identifiers when they do not know where to find one.

**Few optional parameters.** Each optional parameter is a decision the model must make on every call. If a default is right nine times in ten, consider leaving the parameter out of the tool altogether.

### A real failure: the example in the schema

The first version of the order ID parameter was described like this:

```python
"description": "Order ID exactly as printed on the invoice, for example TA-1007."
```

It looks helpful. Then, in a real run, a customer asked about an order that did not exist, and `qwen2.5:7b` replied:

> Could you please provide me with the order ID, which is exactly as printed on the invoice, for example TA-1007?

The model had copied the description, example included, into its reply to the customer. TA-1007 is a real order. It belongs to someone else. In another run the same model, unsure what to look up, called `lookup_order` with an order number it had made up in the same shape.

This is the Week 2 style-guide failure again, in a different place. An example in a schema is an example in the prompt. The current version describes the format in words and carries a comment explaining why:

<!-- check: project/sahayak/tools.py -->
```python
# No example ID here on purpose: a model shown "for example TA-1007" will offer TA-1007 to a customer.
ORDER_ID = {"type": "string", "pattern": r"^TA-\d{4}$",
            "description": "Order ID as printed on the invoice: the letters TA, a hyphen, then four digits."}
```

## What models actually get wrong

A schema makes these mistakes less common. It does not make them go away. In real runs you will see:

- **Invented values.** A small model asked to refund an order it had not looked up called `issue_refund` with the SKU `TR-A123`. No such SKU exists. It made up something SKU-shaped.
- **Wrong types.** `"qty": "2"`, or `true` where a number was expected.
- **Missing required fields.**
- **Extra fields** the model thinks would be useful.
- **Wrapping.** The real arguments nested inside `{"parameters": {...}}` or `{"arguments": {...}}`.
- **Broken JSON.** A missing brace, usually when the arguments are long.
- **The wrong tool entirely**, with perfectly valid arguments. No schema can catch that. It is a subject for Day 4 and for Week 7.

Smaller models make these errors more often. No model makes them never.

## Validating before executing

The check sits between the model's request and your function. If the arguments do not match the schema, the function is never called, and the model gets a message it can act on.

Production code uses the `jsonschema` package. You are going to write the core yourself, once, because it takes about fifty lines and afterwards you will know exactly what "the model follows the schema" means: nothing, until this code runs.

<!-- check: project/sahayak/schema.py -->
```python
def validate(schema: dict, value, path: str = "") -> list[str]:
    """Return a list of human-readable problems. An empty list means valid."""
    where = path or "arguments"
    expected = schema.get("type")
    if expected:
        ok = isinstance(value, _TYPES[expected])
        if expected in ("integer", "number") and isinstance(value, bool):
            ok = False  # in Python, True is an int; in JSON Schema it is not
        if not ok:
            return [f"{where} must be of type {expected}, got {type(value).__name__} ({value!r})"]
```

Two design choices matter here.

**It returns problems. It does not raise.** A list of problems can report everything wrong at once. If the model sent a bad order ID *and* forgot the reason, it should learn both in one round trip, not one per attempt.

**The problems are sentences.** Each one names the field, the rule and the offending value. Compare what the model can do with these two messages:

```text
ValidationError
```

```text
sku 'TR-A123' does not match the required format ^[A-Z]{2}-\d{3}$; missing required field 'reason'
```

The rest of the function walks the other keywords:

<!-- check: project/sahayak/schema.py -->
```python
    problems: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        problems.append(f"{where} must be one of {schema['enum']}, got {value!r}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            problems.append(f"{where} {value!r} does not match the required format {schema['pattern']}")
```

and, for objects, checks required fields and recurses into each property:

<!-- check: project/sahayak/schema.py -->
```python
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                problems.append(f"missing required field '{name}'")
        for name, item in value.items():
            if name in properties:
                problems += validate(properties[name], item, name if not path else f"{path}.{name}")
            elif schema.get("additionalProperties") is False:
                problems.append(f"unknown field '{name}' (allowed: {sorted(properties)})")
    return problems
```

In the harness, validation is one step in the `execute` method, which you will read in full on Day 4:

<!-- check: project/sahayak/agent.py -->
```python
            if cfg.validation:
                problems = validate(tool.parameters, call.args)
                if problems:
                    raise ToolError("invalid_arguments", "; ".join(problems), retryable=True,
                                    hint="Fix the arguments and call the tool again. Ask the customer if you lack a value.")
```

## Strict mode

Several providers offer a stronger guarantee, often called *strict* function calling or structured outputs. You mark a tool as strict, and the provider constrains the model's token generation so that the arguments cannot fail to match the schema. If your provider has it, turn it on.

Keep your own validation anyway, for three reasons. Strict mode usually supports only a subset of JSON Schema, and `pattern` is often not in it. Not every provider or model has it, and your harness should not break when you switch. And a schema checks shape only. `TA-9999` matches the pattern perfectly and is not an order.

Shape is the schema's job. Whether the order exists and belongs to this customer is the tool's job. Whether a refund is allowed is the job of a permission gate in Week 6. Three layers, three different questions.

## Practice

### 1. Rewrite the validator (45 minutes)

Delete the body of `validate` in `sahayak/schema.py`. Write it again to support `type`, `enum`, `pattern`, `minimum`, `maximum`, `minLength`, `maxLength`, `items`, `properties`, `required` and `additionalProperties: false`.

```bash
python -m unittest tests.test_harness.SchemaTests
```

Then add three tests of your own to that class, each for an input you think might break your code. A good one: is `True` an integer? In Python `isinstance(True, int)` is `True`. In JSON, a boolean is not a number.

### 2. Send bad calls on purpose (25 minutes)

Use `ScriptedModel` to make each mistake from the list above, and read what comes back to the model. For example:

```python
from sahayak import Harness, ScriptedModel, PRESETS, call

bad_calls = [
    call("issue_refund", order_id="TA-1003", sku="TR-A123", reason="changed_mind"),
    call("issue_refund", order_id="1003", sku="SP-150"),
    call("issue_refund", order_id="TA-1003", sku="SP-150", reason="did not like it", amount=5000),
    call("lookup_order", parameters={"order_id": "TA-1003"}),
]
config = PRESETS["week3"]
for bad in bad_calls:
    harness = Harness(ScriptedModel([bad, "done"]), config=config, workdir="/tmp/scratch")
    session = harness.start_session("C-102")
    harness.handle(session, "refund please")
    print(session.evidence[0], "\n")
```

For each message, ask: if this were all I knew, could I fix my call in one try?

Now switch validation off by changing one line to `config = PRESETS["week3"].without("validation")`, and run the same four. This is what the model was told before today's work. Look closely at the second one: a raw Python error, naming an internal function, sent to the model as if it were a tool result.

### 3. Write schemas for three tools (25 minutes)

Without looking at `tools.py`, write the `properties` and `required` for:

1. `cancel_order`
2. `escalate_to_human`, which needs a reason, a priority and a summary that the human will read
3. `check_device`, which takes a device serial number: 10 characters, starting with `TR`

Then compare with the real ones. For `escalate_to_human`, look at the `minLength` on `summary` and work out which failure it exists to prevent.

## Check yourself

1. What are the two jobs of a tool's schema?
2. Why is `enum` usually better than a free-text string parameter?
3. What went wrong with "for example TA-1007", and where else in the course did the same thing happen?
4. Why does `validate` return a list of sentences instead of raising on the first problem?
5. The order ID `TA-9999` passes schema validation. Whose job is it to reject it?

<details>
<summary>Answers</summary>

1. It instructs the model, because it is rendered into the prompt, and it is a contract your code can enforce, because it is machine-readable.
2. The value cannot be misspelled or turned into a sentence, the model sees every valid option, and the values can be counted and acted on afterwards.
3. The model repeated the example to a customer as if it were their order, and it was a real order belonging to someone else. The style guide's example date in Week 2 was the same failure.
4. So the model learns every problem in one round trip, in words that say which field broke which rule, and can correct the call in one attempt.
5. The tool's. A schema checks shape. Whether the order exists on this customer's account is checked by `own_order` inside the tool.

</details>

## Done when

- [ ] Your own `validate` passes the schema tests, plus three tests you added
- [ ] You have sent four malformed calls and read the error each produces, with validation on and off
- [ ] You have written schemas for three tools and compared them with the real ones
