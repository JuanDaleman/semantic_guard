"""Traducción del árbol ANTLR al AST de MiniJava-SG."""

from src.contracts import ast_nodes as ast

from .generated.MiniJavaVisitor import MiniJavaVisitor


def position(ctx):
    return ctx.start.line, ctx.start.column


class ASTBuilder(MiniJavaVisitor):
    def visitProgram(self, ctx):
        return ast.ProgramNode(*position(ctx), tuple(map(self.visit, ctx.method())))

    def visitMethod(self, ctx):
        return ast.FunctionDeclNode(
            *position(ctx), ctx.ID().getText(), ast.ValueType(ctx.valueType().getText()),
            tuple(map(self.visit, ctx.param())), self.visit(ctx.block()),
        )

    def visitParam(self, ctx):
        return ast.ParamNode(*position(ctx), ctx.ID().getText(), ast.ValueType(ctx.valueType().getText()))

    def visitBlock(self, ctx):
        return ast.BlockNode(*position(ctx), tuple(map(self.visit, ctx.statement())))

    def visitDeclarationStatement(self, ctx):
        return self.visit(ctx.declaration())

    def visitAssignmentStatement(self, ctx):
        return self.visit(ctx.assignment())

    def visitDeclaration(self, ctx):
        initializer = self.visit(ctx.expr()) if ctx.expr() else None
        return ast.VarDeclNode(
            *position(ctx), ctx.ID().getText(), ast.ValueType(ctx.valueType().getText()), initializer
        )

    def visitAssignment(self, ctx):
        target = ast.VarRefNode(*position(ctx), ctx.ID().getText())
        return ast.AssignStmtNode(*position(ctx), target, self.visit(ctx.expr()))

    def visitWhileStatement(self, ctx):
        return ast.WhileStmtNode(*position(ctx), self.visit(ctx.expr()), self.visit(ctx.block()))

    def visitForStatement(self, ctx):
        """Normaliza el for y conserva el ámbito del bloque original.

        El bloque exterior y el while sintético se ubican en la palabra for.
        El bloque sintético del while se ubica en la llave de apertura del
        cuerpo original. La guarda omitida se ubica en el segundo punto y coma.
        Las líneas empiezan en 1 y las columnas en 0.
        """
        outer_statements = []
        if ctx.init is not None:
            outer_statements.append(self.visit(ctx.init))

        condition = (
            self.visit(ctx.guard) if ctx.guard is not None
            else ast.LiteralNode(ctx.guard_end.line, ctx.guard_end.column, True)
        )
        source_body = self.visit(ctx.block())
        loop_statements = [source_body]
        if ctx.update is not None:
            loop_statements.append(self.visit(ctx.update))
        loop_body = ast.BlockNode(source_body.line, source_body.column, tuple(loop_statements))
        outer_statements.append(ast.WhileStmtNode(*position(ctx), condition, loop_body))
        return ast.BlockNode(*position(ctx), tuple(outer_statements))

    def visitReturnStatement(self, ctx):
        return ast.ReturnStmtNode(*position(ctx), self.visit(ctx.expr()))

    def visitBranch(self, ctx):
        alternate = None
        if ctx.branch():
            nested = self.visit(ctx.branch())
            alternate = ast.BlockNode(nested.line, nested.column, (nested,))
        elif ctx.block(1):
            alternate = self.visit(ctx.block(1))
        return ast.IfStmtNode(*position(ctx), self.visit(ctx.expr()), self.visit(ctx.block(0)), alternate)

    def visitExpr(self, ctx):
        condition = self.visit(ctx.disjunction())
        if ctx.expr():
            return ast.ConditionalExprNode(
                *position(ctx), condition, self.visit(ctx.expr(0)), self.visit(ctx.expr(1))
            )
        return condition

    def _binary(self, ctx):
        children = iter(ctx.getChildren())
        left = self.visit(next(children))
        for operator in children:
            right = self.visit(next(children))
            left = ast.BinaryExprNode(*position(ctx), ast.BinaryOp(operator.getText()), left, right)
        return left

    visitDisjunction = visitConjunction = visitEquality = _binary
    visitRelation = visitAdditive = visitProduct = _binary

    def visitUnary(self, ctx):
        if ctx.primary():
            return self.visit(ctx.primary())
        if ctx.MIN_MAG():
            token = ctx.MIN_MAG().symbol
            operand = ast.LiteralNode(token.line, token.column, int(token.text))
        else:
            operand = self.visit(ctx.unary())
        return ast.UnaryExprNode(*position(ctx), ast.UnaryOp(ctx.start.text), operand)

    def visitPrimary(self, ctx):
        if ctx.expr():
            return self.visit(ctx.expr())
        if ctx.ID():
            return ast.VarRefNode(*position(ctx), ctx.start.text)
        value = int(ctx.start.text) if ctx.DECIMAL() else ctx.start.text == "true"
        return ast.LiteralNode(*position(ctx), value)
