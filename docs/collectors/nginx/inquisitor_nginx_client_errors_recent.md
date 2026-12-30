# inquisitor_nginx_client_errors_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de réponses dont le code est compris entre 400 et 499 sur la fenêtre `event_window`, par fichier d'accès. C'est l'agrégat de tous les refus côté client : les 404 et les 401/403 y sont comptés, en plus de leurs séries dédiées [`inquisitor_nginx_not_found_recent`](inquisitor_nginx_not_found_recent.md) et [`inquisitor_nginx_unauthorized_recent`](inquisitor_nginx_unauthorized_recent.md).

La gauge n'est pas un compteur : elle porte déjà le total de la fenêtre, recalculé à chaque run en relisant la queue du journal. Une règle la compare à un seuil, jamais via `rate()`.

Ce qui la fait monter légitimement : un client qui rafraîchit une page supprimée, une application mono-page qui tâte des URL, un `favicon.ico` absent, un robot d'indexation sur d'anciens liens. Ce qui la fait monter anormalement : une énumération. La différence se lit dans la ventilation, pas dans le total — d'où l'absence de règle dédiée sur cet agrégat.

## Alerte associée

Aucune. La série est contextuelle : elle sert à mettre en perspective `not_found_recent` et `unauthorized_recent`. Un pic de 4xx dont les 404 ne représentent qu'une petite part désigne un problème d'authentification ou de méthode, pas un balayage de chemins.

## Trouver la source

```bash
awk '$9 ~ /^4/ {print $9}' /var/log/nginx/access.log | sort | uniq -c | sort -rn
awk '$9 ~ /^4/ {print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head
grep inquisitor_nginx_client_errors_recent \
    /var/lib/prometheus/node-exporter/inquisitor_nginx.prom
```

La première commande répartit les 4xx par code exact, la seconde par adresse source : une seule adresse dominante est un balayage, une centaine d'adresses pour un même code est un problème applicatif.

## Faux positif

La notion même de faux positif ne s'applique pas vraiment ici : un serveur exposé à Internet vit en permanence avec des 4xx, c'est le bruit de fond du réseau ouvert. C'est précisément pourquoi aucune règle ne porte sur cette série et pourquoi elle n'est pas marquée comme anomalie.

Un contrôle de santé mal configuré, qui interroge une URL inexistante toutes les dix secondes, produit un plancher constant de 360 erreurs par heure. Déclarez-le avant de régler un seuil sur une série voisine.
