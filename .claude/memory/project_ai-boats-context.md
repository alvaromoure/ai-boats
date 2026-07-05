---
name: ai-boats-context
description: Boat rental management system for Ibiza — business context, actors (responsable/brokers/patrones), 6 core problems (P1-P6), WhatsApp-first approach
metadata:
  type: project
---

Sistema de gestión de alquiler de barcos en Ibiza para un amigo del usuario. Empresa con 10-25 barcos, brokers que consiguen clientes, y patrones (capitanes).

**Why:** La gestión actual es 100% manual por WhatsApp y caótica. Problemas: info incompleta de brokers (P1), monitoreo manual de grupo WhatsApp (P2), pagos sin consolidar (P3), opciones sin respuesta (P4), falta de recordatorios (P5), patrones preguntando todo el día (P6). La app de inventario actual es cerrada sin API.

**How to apply:** Todo diseño debe priorizar WhatsApp como canal principal (brokers y patrones NO usan web). Admin panel solo para el responsable. Presupuesto bajo (~27-53€/mes total incluyendo hosting+APIs). Stack: Python 3.14, FastAPI, PostgreSQL, Claude API, WhatsApp Business Cloud API, Docker en Hetzner VPS.
