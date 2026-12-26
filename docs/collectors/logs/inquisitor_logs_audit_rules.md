# inquisitor_logs_audit_rules

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Nombre de règles d'audit actuellement chargées dans le noyau. Le collecteur lance `auditctl -l` et compte les lignes, en excluant celles qui commencent par `no rules`. La série n'est émise que si `auditctl` est installé et a accepté de lister les règles, ce qui exige `CAP_AUDIT_CONTROL` : le noyau garde `AUDIT_LIST_RULES` derrière cette capacité, et sans elle [`inquisitor_logs_audit_unreadable`](inquisitor_logs_audit_unreadable.md) passe à 1.

Un auditd actif mais sans aucune règle n'enregistre rien : la valeur 0 est donc équivalente à un audit éteint, sans que `inquisitor_logs_audit_disabled` ne le signale. Une baisse du nombre de règles est tout aussi parlante : quelqu'un a retiré la surveillance d'un chemin précis avant d'y toucher.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Le nombre de règles attendu dépend entièrement du jeu de règles déployé sur l'hôte, donc aucun seuil générique n'a de sens ; c'est la variation qu'il faut surveiller.

## Trouver la source

```bash
auditctl -l
auditctl -s
systemctl is-active auditd
```

`auditctl -l` refait la lecture de l'agent et montre les règles une par une, donc celles qui manquent. `auditctl -s` dit si le drapeau `enabled` vaut 2, auquel cas les règles sont verrouillées et n'ont pas pu être retirées à chaud. `systemctl is-active auditd` dit si le service qui charge les règles au démarrage tourne.

## Faux positif

Aucun faux positif connu. Un hôte sans fichier de règles déployé reste légitimement à 0 : la métrique ne porte pas d'anomalie précisément pour cette raison.
