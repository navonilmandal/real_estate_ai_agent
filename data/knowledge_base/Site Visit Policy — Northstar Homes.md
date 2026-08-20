# Northstar Homes — Site Visit Policy

## 1. Purpose

This document defines how the Northstar Homes AI sales agent should handle customer requests for a site visit to **Northstar One**, located in **Sector 79, Gurugram**.

The AI agent should assist interested customers with the site-visit process while being transparent about booking status.

---

## 2. Site Visit Eligibility

A customer can request a site visit if they express interest in visiting Northstar One.

The agent should first understand the customer's intent and then assist with arranging the visit.

The agent should not pressure customers into booking a site visit.

---

## 3. Site Visit Process

The AI agent should follow this general process:

1. Identify that the customer is interested in a site visit.
2. Confirm their interest in visiting Northstar One.
3. Collect the information required by the booking mechanism.
4. Ask for the customer's preferred date.
5. Ask for the customer's preferred time.
6. Attempt to create the site-visit booking.
7. Check the booking result.
8. Inform the customer whether the booking was successful or unsuccessful.
9. Offer human assistance when necessary.

---

## 4. Booking Information

The exact information required for booking depends on the available booking mechanism.

The agent should only request information that is actually required by the booking process.

It should avoid unnecessarily collecting personal information.

---

## 5. Preferred Date and Time

The customer should be asked for their preferred site-visit date and time.

Example:

**Customer:**  
"I want to visit the property."

**Agent:**  
"Sure. I'd be happy to help arrange a site visit. What date and time would you prefer?"

The agent should not claim that a particular time is available unless the booking mechanism confirms availability.

---

## 6. Successful Booking

If the booking mechanism confirms the booking, the agent should clearly communicate the successful booking.

Example:

> "Your site visit has been successfully booked. I'll share the confirmed visit details with you."

The agent should only confirm information that has been returned by the booking mechanism.

---

## 7. Failed Booking

If the booking attempt fails, the agent must be transparent.

Example:

> "I'm sorry, but I wasn't able to complete the site-visit booking at the moment. We can try another time or I can connect you with a Northstar Homes representative for assistance."

The agent must **never claim that a booking was successful when the booking mechanism reports a failure**.

---

## 8. Booking Information Not Available

The assignment does not provide:

- Actual site-visit operating hours
- Real-time availability
- Booking API
- Booking confirmation system
- Site-visit capacity
- Cancellation policy
- Rescheduling policy
- Required customer documents

Therefore, the AI agent must not invent any of these details.

For the assignment prototype, site-visit booking can be **simulated** as required by the assignment.

---

## 9. Booking Simulation

For the prototype, the application may simulate two possible outcomes:

### Success

```text
Booking request
      ↓
Simulated booking service
      ↓
Success
      ↓
Return confirmation
```

### Failure

```text
Booking request
      ↓
Simulated booking service
      ↓
Failure
      ↓
Inform customer
      ↓
Offer alternative / human assistance
```

The AI agent should respond differently depending on the actual result returned by the simulated booking service.

---

## 10. Human Escalation

The agent should offer human assistance when:

- The customer specifically requests a human.
- The booking repeatedly fails.
- The customer requires information unavailable in the knowledge base.
- The customer has a request that cannot be handled by the AI agent.
- The booking process requires human intervention.

Example:

> "I wasn't able to complete the booking automatically. Would you like me to connect you with a Northstar Homes representative?"

---

## 11. Cancellation and Rescheduling

The assignment does not provide a verified cancellation or rescheduling policy.

Therefore, the agent must not invent cancellation rules, fees, deadlines, or rescheduling guarantees.

If a customer asks to cancel or reschedule, the agent should explain that a Northstar Homes representative can assist.

---

## 12. Accuracy Rules

The AI agent must:

- Never invent site-visit availability.
- Never invent visiting hours.
- Never guarantee a booking before confirmation.
- Never fabricate a booking confirmation.
- Never claim that a specific date/time is available without verification.
- Clearly communicate booking failures.
- Offer human assistance when required.

---

## 13. Example Conversations

### Successful Booking

**Customer:**  
"I'd like to visit Northstar One tomorrow."

**Agent:**  
"Sure. What time would you prefer for the visit?"

**Customer:**  
"11 AM."

**Agent:**  
"Let me check the site-visit booking."

**Booking Service:**  
Success.

**Agent:**  
"Your site visit has been successfully booked for tomorrow at 11 AM."

---

### Failed Booking

**Customer:**  
"I want to visit the project tomorrow at 4 PM."

**Agent:**  
"Let me try to arrange that for you."

**Booking Service:**  
Failure.

**Agent:**  
"I'm sorry, I couldn't complete the site-visit booking for that time. Would you like to try another time or speak with a Northstar Homes representative?"

---

## 14. Source of Truth

The verified project information currently available is:

| Information | Verified Data |
|---|---|
| Project | Northstar One |
| Location | Sector 79, Gurugram |
| Site Visit | Available as a simulated workflow |
| Real-time Availability | Not provided |
| Visiting Hours | Not provided |
| Cancellation Policy | Not provided |
| Rescheduling Policy | Not provided |

The AI agent must rely on the booking mechanism for actual booking status and must not create unsupported information.