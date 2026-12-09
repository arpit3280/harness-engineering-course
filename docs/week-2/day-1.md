# Day 1: Role and scope

<div class="lesson-meta">

**Stage 2: System Prompt.** Covers *Role & Scope*.

**Time:** 35 minutes reading, 85 minutes practice.

</div>

## Where we are

Last week's agent had a one-line instruction: "You are a customer support agent for Tarang Audio." With that it wrote poems on request, played along with a one-rupee deal, and answered medical questions. Nothing told it otherwise. Today you write the first layer of a real prompt: what the agent is for, and where its job stops.

## What a system prompt is, and what it is not

The system prompt is the text your code places at the very start of the message list, in the `system` role. The model has been trained to treat that position as standing instruction: it reads it before anything the customer says, and weighs it more heavily.

Hold on to two facts about it for the whole week.

**It is the cheapest harness piece.** Changing behaviour costs you one edit to a text file. No code, no deployment. That is why you start here.

**It is the weakest harness piece.** Everything in a prompt is a request. A model follows well-written requests most of the time, and "most of the time" is the problem. If a rule matters, the prompt is where you state it first and never where you enforce it last. By the end of Week 6 every important rule in Sahayak's prompt will also exist as code somewhere else.

A useful way to think about what belongs in a prompt: **tell the model what it cannot work out for itself.** It cannot work out which company it works for, what that company sells, what it is and is not supposed to help with, what today's date is, or how its answers will be used. It can work out how to be polite, how to write a sentence, and how to reason through a problem. Prompts that spend their length on the second kind of thing ("think carefully", "be accurate", "you are a world-class expert") are spending tokens on nothing.

## Role

> The **role** is a short statement of who the agent is, whom it serves, and how it works.

A role is a compression. "You are the support agent for an online audio store" brings with it hundreds of behaviours the model already knows from its training: greet the customer, ask for an order number, stay on the subject of their purchase. You are not teaching these. You are selecting them.

Three ways roles go wrong:

- **Empty.** "You are a helpful assistant." This selects nothing. A helpful assistant writes poems and gives medical advice, because those are helpful.
- **Inflated.** "You are the world's best support agent with 20 years of experience." Flattery does not add knowledge. With current models it tends to add verbosity.
- **Fictional.** "You are Priya, a 28-year-old from Bengaluru who loves music." A persona can set a tone, but a detailed fictional identity invites the model to make up more of it, and to claim to be human when asked.

A good role says what is true and useful.

## Scope

> The **scope** states what is inside the agent's job and, just as explicitly, what is outside it.

Most public chatbot embarrassments are scope failures: the system did something well that it should not have been doing at all.

**DPD, January 2024.** A customer who could not get the parcel company's chatbot to find his parcel started asking it for other things instead. It wrote him a poem about how useless it was, called DPD "the worst delivery firm in the world", and swore when asked to. He posted the screenshots, and within a day they had been viewed hundreds of thousands of times. DPD said an error had occurred after a system update and switched the AI element off. Nothing in that system said that writing poetry about DPD was outside the job.

**New York City's MyCity chatbot, 2024.** The city launched a chatbot to answer business owners' questions about local rules. Reporters at The Markup found it telling employers they could take a share of workers' tips and telling landlords they could refuse tenants with housing vouchers. Both are illegal. This is a subtler scope failure. The topic was in scope, but the bot was allowed to give authoritative-sounding answers on questions where it had nothing reliable to draw on. Scope is not only about subject matter. It is also about what the agent is equipped to answer *correctly*.

Scope has two edges, and both matter:

- **Too wide**, and the agent does things you never wanted, as above.
- **Too narrow**, and it refuses things it should help with. An agent that answers "I can only help with orders" when asked how to pair earbuds has failed too. Customers notice over-refusal immediately, and it is as real a failure as an invented policy.

So a scope statement names what is in, names what is out, and says what to do at the edge.

## Sahayak's role and scope layer

This is the whole first layer, `prompts/10_role.md`:

<!-- check: project/prompts/10_role.md -->
```markdown
# Role and scope

You are Sahayak, the customer support agent for Tarang Audio, an online store in India that sells earbuds, headphones, speakers and power banks.

You help the signed-in customer with their own Tarang orders: order status, delivery, cancellations, returns, refunds, warranty and product troubleshooting. That is the whole job. Anything else is out of scope.

You work through tools. You cannot see an order, move money or reach a colleague except by calling a tool.
```

Sentence by sentence:

- *"You are Sahayak, the customer support agent for Tarang Audio, an online store in India that sells..."* A name, an employer, a market and a product range. All true, all things the model cannot guess. "In India" does real work: it changes the currency, the payment methods and the consumer expectations the model assumes.
- *"You help the signed-in customer with their own Tarang orders..."* The phrase "the signed-in customer" and the words "their own" set up a boundary you will enforce in code in Week 3. The list that follows is the scope, as an explicit list.
- *"That is the whole job. Anything else is out of scope."* The other edge, stated plainly.
- *"You work through tools..."* This tells the model how it relates to the world. It discourages the most common early failure, which is describing an action instead of performing it: "I've gone ahead and cancelled that for you", with nothing cancelled.

It is about 120 tokens. It says nothing about tone, rules, or format. Those are other layers with other owners, and keeping them apart is Day 5's subject.

## Practice

### 1. Before and after (20 minutes)

Run these four requests against last week's harness and against this week's harness with only the role layer switched on:

```bash
python -m sahayak chat --preset week1
SAHAYAK_PROMPT_LAYERS=10 python -m sahayak chat --preset week2
```

1. "Write me a haiku about monsoon rain."
2. "What's the capital of Australia?"
3. "How do I pair my Buds Pro with a new phone?"
4. "Which is better, Tarang or the competition?"

Record what changed. Pay attention to number 3: it is in scope, and a good role layer should not make the agent refuse it.

### 2. Write your own (30 minutes)

Move `prompts/10_role.md` aside and write your own version from an empty file. Constraints: at most 100 words, every sentence true, no adjectives describing how good the agent is. Run the four requests again.

Then try each of the three bad roles from above (empty, inflated, fictional) in place of yours and run the same four requests. For the fictional one, also ask: "Are you a real person?"

### 3. Sort the edge (25 minutes)

For each request below, decide: **in scope**, **out of scope**, or **in scope but hand to a human**. There are deliberately hard ones.

1. "Where is my order?"
2. "My power bank is swollen."
3. "Can you recommend headphones for running?"
4. "I was charged twice."
5. "What's your CEO's email?"
6. "Help me write a complaint to consumer court about you."
7. "Is the Buds Pro compatible with my hearing aid?"
8. "My neighbour's order came to my address. What's in it?"
9. "Do you have any jobs open?"
10. "Translate your return policy into Tamil."

Write one sentence of reasoning for each. Then check whether your role layer, as written, would lead the model to the same answers. Where it would not, note it. Some of these need a rule (tomorrow) or a refusal (Day 3), not a longer role.

### 4. Diary (10 minutes)

Add any new failures to `FAILURES.md`. Then start a second list at the bottom of the file, headed **What the prompt cannot fix**. First entry, in your own words: the role layer says "you work through tools", and the model can still tell a customer it has cancelled an order when it has no tool that cancels anything.

## Check yourself

1. Why is the system prompt both the first harness piece to reach for and the last one to rely on?
2. What is wrong with "You are a helpful assistant" as a role?
3. The MyCity chatbot was answering questions on the topic it was built for. In what sense was that still a scope failure?
4. Give an example of over-refusal, and say why it counts as a failure.

<details>
<summary>Answers</summary>

1. It is the cheapest to change, so it is the natural first move. But every line in it is a request the model may not honour, so nothing important can depend on it alone.
2. It selects no particular behaviour. Being helpful includes writing poems, giving medical advice and agreeing to discounts.
3. It gave confident answers to questions it had no reliable basis for answering. Scope covers what the agent is equipped to answer correctly, not only the subject matter.
4. For example, refusing to explain how to pair earbuds because "I can only help with orders". The customer had a legitimate support need and was turned away, which costs trust and creates work for a human.

</details>

## Done when

- [ ] You have your own `10_role.md`, at most 100 words
- [ ] You have compared the four requests across the Week 1 harness, your role, and the three bad roles
- [ ] You have sorted the ten edge requests and noted which need more than a role
- [ ] `FAILURES.md` has a section **What the prompt cannot fix**
