# inquisitor_logs_audit_lost

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre d'événements d'audit que le noyau a perdus depuis le démarrage, repris du champ `lost` de `auditctl -s`. La série n'est émise que si `auditctl` est installé et si l'agent dispose de `CAP_AUDIT_CONTROL` : sans cette capacité, la lecture d'état est refusée et [`inquisitor_logs_audit_unreadable`](inquisitor_logs_audit_unreadable.md) passe à 1.

Le compteur monte quand le noyau produit des événements plus vite qu'auditd ne les consomme. Chaque unité perdue est un appel système qui n'a laissé aucune trace. Une progression régulière signifie que l'audit de cet hôte est incomplet en permanence, donc qu'un événement manquant dans un rapport ne prouve rien.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Elle se lit en variation, et se croise avec `inquisitor_logs_audit_backlog`, qui dit si la file est saturée au moment de la mesure.

## Trouver la source

```bash
auditctl -s
auditctl -l
systemctl is-active auditd
```

`auditctl -s` refait la lecture de l'agent : les champs `lost`, `backlog` et `backlog_limit` se lisent ensemble. `auditctl -l` montre le nombre de règles chargées, souvent la cause d'un débit d'événements trop élevé. `systemctl is-active auditd` dit si le démon qui vide la file tourne bien.

## Faux positif

Aucun faux positif connu. Un compteur non nul hérité d'une rafale ancienne ne redescend jamais : il ne repart à zéro qu'au redémarrage de l'hôte.
