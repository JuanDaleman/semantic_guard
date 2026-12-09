grammar MiniJava;

program : method+ EOF ;
method : valueType ID '(' (param (',' param)*)? ')' block ;
param : valueType ID ;
valueType : 'int' | 'boolean' ;
block : '{' statement* '}' ;
statement
    : block                               # nestedBlock
    | valueType ID ('=' expr)? ';'        # declaration
    | ID '=' expr ';'                     # assignment
    | branch                              # conditionalStatement
    | 'return' expr ';'                   # returnStatement
    ;
branch : 'if' '(' expr ')' block ('else' (block | branch))? ;
expr : disjunction ('?' expr ':' expr)? ;
disjunction : conjunction ('||' conjunction)* ;
conjunction : equality ('&&' equality)* ;
equality : relation (('==' | '!=') relation)* ;
relation : additive (('<' | '<=' | '>' | '>=') additive)* ;
additive : product (('+' | '-') product)* ;
product : unary (('*' | '/' | '%') unary)* ;
unary : '-' MIN_MAG | ('!' | '-') unary | primary ;
primary : DECIMAL | 'true' | 'false' | ID | '(' expr ')' ;

MIN_MAG : '2147483648' ;
DECIMAL : '0' | [1-9][0-9]* ;
RESERVED : 'abstract' | 'assert' | 'break' | 'byte' | 'case' | 'catch'
    | 'char' | 'class' | 'const' | 'continue' | 'default' | 'do' | 'double'
    | 'enum' | 'extends' | 'final' | 'finally' | 'float' | 'for' | 'goto'
    | 'implements' | 'import' | 'instanceof' | 'interface' | 'long' | 'native'
    | 'new' | 'package' | 'private' | 'protected' | 'public' | 'short'
    | 'static' | 'strictfp' | 'super' | 'switch' | 'synchronized' | 'this'
    | 'throw' | 'throws' | 'transient' | 'try' | 'void' | 'volatile' | 'while'
    | 'null' | '_' ;
ID : [A-Za-z_] [A-Za-z_0-9]* ;
DECREMENT : '--' ;
LINE_COMMENT : '//' ~[\r\n]* -> skip ;
BLOCK_COMMENT : '/*' .*? ('*/' {self.skip()} | EOF) ;
WS : [ \t\r\n]+ -> skip ;
