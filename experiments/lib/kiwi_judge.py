"""Run the unchanged common judge, adding the shared R4-K LangSmith tag."""
import lstrace
from judge import main
original = lstrace.trace_llm
def tagged(arm, *args, **kwargs):
    tags = list(kwargs.pop('extra_tags', ()))
    if arm == 'R4-X' and 'R4-K' not in tags:
        tags.append('R4-K')
    return original(arm, *args, extra_tags=tuple(tags), **kwargs)
lstrace.trace_llm = tagged
if __name__ == '__main__':
    main()
