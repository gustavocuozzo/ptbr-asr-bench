### WER (%)

| model                     |   lapsbm |   fleurs |   mls |    cv |   callcenter-a |   callcenter-b |   callcenter-c |
|:--------------------------|---------:|---------:|------:|------:|---------------:|---------------:|---------------:|
| cpqd-callcenter@cpu-4t-ws |     8.44 |    13.07 | 21.57 | 20.15 |          27.98 |          36.66 |          25.65 |
| cpqd-general@cpu-4t-ws    |     4.83 |     8.34 | 14.9  | 14.13 |          30.21 |          38.03 |          27.69 |
| hermes-preview@cpu-4t     |     2.38 |     5.07 |  6.73 |  6.32 |          15.54 |          17.46 |          15.64 |
| saga-preview@cpu-4t       |     2.17 |     4.51 |  5.4  |  4.02 |          13.88 |          19.76 |          14    |
| whisper-large-v3@cpu-4t   |     2.2  |     3.63 |  6.86 |  6.05 |          34.76 |          34.12 |          30.75 |

### Deletions (% of reference words)

| model                     |   lapsbm |   fleurs |   mls |   cv |   callcenter-a |   callcenter-b |   callcenter-c |
|:--------------------------|---------:|---------:|------:|-----:|---------------:|---------------:|---------------:|
| cpqd-callcenter@cpu-4t-ws |     2.26 |     2.4  |  6.1  | 4.41 |          10.19 |          14.59 |           7.22 |
| cpqd-general@cpu-4t-ws    |     0.97 |     1.05 |  3.8  | 2.43 |           9.56 |          14.68 |           7.41 |
| hermes-preview@cpu-4t     |     0.29 |     0.45 |  1.32 | 0.98 |           4.84 |           5.25 |           3.62 |
| saga-preview@cpu-4t       |     0.35 |     0.5  |  1.33 | 0.59 |           5.31 |           7.26 |           4.14 |
| whisper-large-v3@cpu-4t   |     0.3  |     0.48 |  1.27 | 0.57 |          10.19 |          10.63 |          10.56 |

### Insertions (% of reference words)

| model                     |   lapsbm |   fleurs |   mls |   cv |   callcenter-a |   callcenter-b |   callcenter-c |
|:--------------------------|---------:|---------:|------:|-----:|---------------:|---------------:|---------------:|
| cpqd-callcenter@cpu-4t-ws |     0.5  |     1.81 |  1.12 | 2.08 |           3.55 |           2.37 |           4.25 |
| cpqd-general@cpu-4t-ws    |     0.42 |     1.81 |  1.15 | 2.16 |           3.33 |           2.27 |           4.35 |
| hermes-preview@cpu-4t     |     0.39 |     1.38 |  0.53 | 0.63 |           2.81 |           2.98 |           4.09 |
| saga-preview@cpu-4t       |     0.24 |     0.99 |  0.35 | 0.3  |           2.29 |           2.76 |           3.61 |
| whisper-large-v3@cpu-4t   |     0.37 |     0.75 |  0.48 | 1.05 |           5.66 |           5.77 |           4.82 |

### RTF (processing time / audio duration)

| model                     |   lapsbm |   fleurs |   mls |    cv |   callcenter-a |   callcenter-b |   callcenter-c |
|:--------------------------|---------:|---------:|------:|------:|---------------:|---------------:|---------------:|
| cpqd-callcenter@cpu-4t-ws |    0.155 |    0.161 | 0.173 | 0.168 |          0.2   |          0.216 |          0.21  |
| cpqd-general@cpu-4t-ws    |    0.105 |    0.112 | 0.115 | 0.119 |          0.153 |          0.139 |          0.138 |
| hermes-preview@cpu-4t     |    0.085 |    0.071 | 0.072 | 0.082 |          0.107 |          0.105 |          0.104 |
| saga-preview@cpu-4t       |    0.043 |    0.033 | 0.03  | 0.041 |          0.056 |          0.053 |          0.052 |
| whisper-large-v3@cpu-4t   |    1.833 |    0.77  | 0.702 | 1.704 |          3.349 |          3.118 |          3.237 |

### Test sets

| dataset      |    n |   hours |
|:-------------|-----:|--------:|
| lapsbm       |  700 |    0.9  |
| fleurs       |  919 |    3.24 |
| mls          |  871 |    3.74 |
| cv           | 9605 |   12.83 |
| callcenter-a |  946 |    0.63 |
| callcenter-b | 1861 |    1.35 |
| callcenter-c | 2570 |    1.79 |
