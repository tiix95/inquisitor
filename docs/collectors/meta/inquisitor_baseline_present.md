# inquisitor_baseline_present

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans le `.prom` du collecteur |
| Type | gauge |
| Labels | `collector`, `tier` |
| Anomalie | non |
| Alerte | `InquisitorNoBaseline` |
| Option | aucune |

## Ce qu'elle mesure

1 quand une baseline a été capturée pour ce collecteur, 0 sinon. Elle n'est émise que par les collecteurs qui gèrent une baseline ; sur les autres, son absence est normale. À 0, toutes les comparaisons du collecteur restent muettes par conception : les métriques de type `unexpected`, `changed` ou `missing` ne sont pas émises du tout, et l'hôte n'est donc surveillé qu'à moitié pour ce domaine.

## Alerte associée

`InquisitorNoBaseline`, sévérité `warning`, avec une clause `for: 1h` :

```promql
inquisitor_baseline_present == 0
```

L'heure de délai laisse le temps de capturer la baseline juste après une installation, sans laisser l'oubli passer inaperçu. La règle n'est pas cosmétique : tant qu'elle est en vol, aucun changement inattendu sur ce collecteur ne sera signalé.

## Trouver la source

```bash
ls -l /var/lib/inquisitor/baseline/
inquisitor list
inquisitor baseline --collector fim
```

Le répertoire d'état, en mode 0700, contient un fichier JSON par collecteur : un fichier manquant est exactement ce que la métrique rapporte. `inquisitor list` dit quels collecteurs existent et sur quel tier, donc quel journal lire ensuite. La dernière commande capture la baseline du collecteur concerné, à ne lancer qu'une fois l'hôte connu comme sain.

## Faux positif

Aucun faux positif connu. Sur un hôte neuf, la valeur 0 est attendue jusqu'à la première capture, et c'est précisément le délai d'une heure de la règle qui couvre ce cas. Un collecteur désactivé fait disparaître la série au lieu de la mettre à 0.
