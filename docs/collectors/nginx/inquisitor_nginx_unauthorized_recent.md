# inquisitor_nginx_unauthorized_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de réponses de code 401 ou 403 sur la fenêtre `event_window`, par fichier d'accès. Les deux codes sont comptés ensemble : 401 est un refus d'authentification HTTP, 403 un refus d'accès, qu'il vienne d'une directive `deny`, d'un `auth_basic` échoué ou de permissions de fichier.

La gauge porte le total de la fenêtre, recalculé à chaque run depuis la queue du journal ; comparez-la à un seuil, pas via `rate()`.

C'est la série à lire quand quelqu'un essaie d'entrer par une zone protégée. Un pic sur un chemin unique, avec peu d'adresses sources, est une tentative de force brute sur un `auth_basic` — le pendant HTTP de ce que [`inquisitor_accounts_auth_failures_recent`](../accounts/inquisitor_accounts_auth_failures_recent.md) voit sur SSH.

## Alerte associée

Aucune règle dédiée. Le volume de refus d'accès dépend trop du site : un serveur avec une zone `/admin` protégée et indexée voit des 401 en permanence, un serveur sans authentification n'en voit jamais. Un seuil générique serait soit muet, soit bruyant.

Si la zone protégée compte, ajoutez une règle locale sur `inquisitor_nginx_unauthorized_recent{log="..."}` avec un seuil observé sur plusieurs jours.

## Trouver la source

```bash
awk '$9 == 401 || $9 == 403 {print $9, $7}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -20
awk '$9 == 401 || $9 == 403 {print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head
grep -E 'auth_basic|deny ' /etc/nginx/sites-enabled/*
```

Les deux premières commandes séparent « un chemin, beaucoup de tentatives » de « beaucoup de chemins, une adresse ». La troisième rappelle quelles zones sont censées refuser du monde.

## Faux positif

Un `deny all` sur un répertoire interne, interrogé par un robot d'indexation ou par un ancien lien, génère des 403 constants sans qu'aucune intervention ne soit nécessaire.

Un client qui a mémorisé un mot de passe obsolète réessaie en boucle et produit des dizaines de 401 par heure, à lui tout seul. Vérifiez l'adresse source avant d'escalader : un utilisateur légitime et un attaquant laissent ici la même trace.
