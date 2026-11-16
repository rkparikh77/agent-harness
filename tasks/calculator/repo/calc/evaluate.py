from .tokens import tokenize

class _Parser:
    def __init__(self, tokens):
        self.toks, self.i = tokens, 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def expr(self):
        # lowest precedence: + and -
        value = self.term()
        while self.peek() in ("+", "-", "*", "/"):
            op = self.take()
            rhs = self.term()
            if op == "+": value += rhs
            elif op == "-": value -= rhs
            elif op == "*": value *= rhs
            else: value /= rhs
        return value

    def term(self):
        # should handle * and / before returning to expr
        return self.factor()

    def factor(self):
        tok = self.take()
        if tok == "(":
            value = self.expr()
            if self.take() != ")":
                raise ValueError("missing )")
            return value
        if tok == "-":
            return -self.factor()
        if isinstance(tok, float):
            return tok
        raise ValueError(f"unexpected token {tok!r}")

def evaluate(expr):
    p = _Parser(tokenize(expr))
    value = p.expr()
    if p.peek() is not None:
        raise ValueError("trailing input")
    return value
