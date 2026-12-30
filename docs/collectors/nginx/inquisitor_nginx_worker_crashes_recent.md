# inquisitor_nginx_worker_crashes_recent

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | `log`, `window` |
| Anomalie | non |
| Alerte | `InquisitorNginxWorkerCrash` (critical) |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de lignes du journal d'erreurs, sur la fenêtre `event_window`, contenant `exited on signal`. C'est le message que le processus maître écrit quand un de ses workers meurt sur un signal au lieu de se terminer proprement.

La gauge porte le total de la fenêtre, recalculé à chaque run : un seuil, pas un `rate()`.

Un worker qui meurt sur un signal est, dans l'ordre de probabilité : tué par le noyau faute de mémoire, victime d'un défaut de segmentation dans nginx ou dans un de ses modules, ou arrêté par un signal envoyé à la main. Les deux premiers cas comptent : un plantage répété sous trafic est la façon dont une corruption mémoire s'annonce, et la requête qui l'a provoqué se trouve dans le journal d'accès au même horodatage.

Le service, lui, reste debout : le maître relance un worker aussitôt, donc [`inquisitor_nginx_service_active`](inquisitor_nginx_service_active.md) ne bouge pas. Sans cette série, le plantage passe inaperçu.

## Alerte associée

`InquisitorNginxWorkerCrash`, sévérité `critical`, **sans `for`**.

```promql
inquisitor_nginx_worker_crashes_recent > 0
```

Pas de délai : l'événement est déjà passé quand la mesure le rapporte, attendre ne le confirmerait pas davantage. C'est la seule règle `critical` du groupe des constats.

## Trouver la source

```bash
grep -F 'exited on signal' /var/log/nginx/error.log | tail -20
journalctl -k --since -1h | grep -i 'segfault\|oom-kill\|Killed process'
coredumpctl list nginx
```

La première commande donne le PID et le numéro de signal : 11 est un défaut de segmentation, 9 une mise à mort par le noyau ou par un humain, 6 un abandon interne. Le journal noyau tranche entre le manque de mémoire et le plantage. `coredumpctl` dit si une image mémoire a été conservée, seul moyen d'instruire un vrai bogue.

Relevez l'horodatage de la ligne et cherchez les requêtes de la même seconde dans le journal d'accès : c'est le chemin qui a fait tomber le worker.

## Faux positif

Un `nginx -s stop` brutal, ou un `kill` manuel pendant une intervention, laisse la même trace qu'un plantage. Vérifiez le signal : un 15 ou un 3 à l'heure d'une opération d'administration n'est pas un incident.

Une montée de version du paquet nginx redémarre les workers, mais proprement : elle ne produit pas cette ligne. En revanche, un module tiers rechargé sans redémarrage complet peut faire mourir les workers sur un signal pendant la transition.

Une mise à mort par le noyau faute de mémoire n'est pas un bogue de nginx : la cause est ailleurs sur l'hôte, et [`inquisitor_logs_kernel_oom_recent`](../logs/inquisitor_logs_kernel_oom_recent.md) le confirme.
