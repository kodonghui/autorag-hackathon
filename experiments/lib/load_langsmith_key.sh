# Source this file: loads ONLY LANGSMITH_API_KEY from ai-keys.env (other keys in that file are not loaded). Prints nothing.
LANGSMITH_API_KEY="$(sed -n 's/^\(export \)\{0,1\}LANGSMITH_API_KEY=//p' /home/orca/.config/corthex/ai-keys.env | head -1 | sed 's/^["'\'']//; s/["'\'']$//')"
export LANGSMITH_API_KEY
export LANGSMITH_PROJECT=autorag-hackathon
