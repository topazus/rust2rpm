import ast
import ctypes
import functools
import platform
import sys

import pyparsing as pp
from pyparsing import ParseException

pp.ParserElement.enablePackrat()

# ConfigurationPredicate :
#      ConfigurationOption
#    | ConfigurationAll
#    | ConfigurationAny
#    | ConfigurationNot
# ConfigurationOption :
#    IDENTIFIER (= (STRING_LITERAL | RAW_STRING_LITERAL))?
# ConfigurationAll
#    all ( ConfigurationPredicateList? )
# ConfigurationAny
#    any ( ConfigurationPredicateList? )
# ConfigurationNot
#    not ( ConfigurationPredicate )
# ConfigurationPredicateList
#    ConfigurationPredicate (, ConfigurationPredicate)* ,?

# cfg(target_os = "macos")
# cfg(any(foo, bar))
# cfg(all(unix, target_pointer_width = "32"))
# cfg(not(foo))

IDENT_CHARS = pp.alphas + '_', pp.alphanums + '_'

def _call(word, arg):
    return pp.Group(pp.Literal(word) + pp.Suppress('(') + arg + pp.Suppress(')'))

@functools.cache
def cfg_grammar():
    pred = pp.Forward()

    ident = pp.Word(IDENT_CHARS[0], IDENT_CHARS[1])
    option = pp.Group(ident + pp.Optional(pp.Suppress('=') + pp.quotedString))

    not_ = _call('not', pred)

    # pp.pyparsing_common.comma_separated_list?
    # any_ = _call('any', pp.pyparsing_common.comma_separated_list(pred))
    # all_ = _call('all', pp.pyparsing_common.comma_separated_list(pred))
    # all_ = _call('all', pp.delimited_list(pred))

    any_ = _call('any', pred + pp.ZeroOrMore(pp.Suppress(',') + pred))
    all_ = _call('all', pred + pp.ZeroOrMore(pp.Suppress(',') + pred))

    pred <<= not_ | any_ | all_ | option

    grammar = _call('cfg', pred)
    return grammar

@functools.cache
def evaluate_variable(name):
    # print(f'evaluate_variable: {expr}')
    match name:
        case 'target_arch':
            return platform.machine()

        case 'target_os':
            return 'linux'

        case 'target_family':
            return 'unix'

        case 'unix':
            return evaluate_variable('target_family') == 'unix'

        case 'windows':
            return evaluate_variable('target_family') == 'windows'

        case 'target_env':
            # Key-value option set with further disambiguating information about the
            # target platform with information about the ABI or libc used
            return ...

        case 'target_endian':
            return sys.byteorder

        case 'target_pointer_width':
            return str(ctypes.sizeof(ctypes.c_void_p) * 8)

        case 'target_vendor':
            return 'unknown'

        case _:
            print(f'Unknown variable {name}, assuming False')
            return False

def evaluate(expr, nested=False):
    # print(f'evaluate: {expr}')
    if hasattr(expr, 'asList'):
        expr = expr.asList()  # compat with pyparsing 2.7.x
    match expr:
        case ['cfg', subexpr] if not nested:
            return evaluate(subexpr, True)
        case ['not', subexpr] if nested:
            return not evaluate(subexpr, True)
        case ['all', *args] if nested:
            return all(evaluate(arg, True) for arg in args)
        case ['any', *args] if nested:
            return any(evaluate(arg, True) for arg in args)
        case [variable, value] if nested:
            v = ast.literal_eval(value)
            x = evaluate_variable(variable)
            return x == v
        case [variable] if nested:
            x = evaluate_variable(variable)
            return x
        case _:
            raise ValueError

def parse_and_evaluate(expr):
    parsed = cfg_grammar().parseString(expr)
    return evaluate(parsed[0])
