module Parse (parse) where

import Control.Applicative ((<|>))
import Control.Monad (guard)
import Control.Monad.State.Strict
import Data.Char (digitToInt, isDigit)
import Data.Maybe (fromMaybe)
import Kit

-- | Writes so many terms, with some parentheses still open.
sheet :: Int -> Int -> Dice String
sheet 0 open = pure (replicate open ')')
sheet terms open = do
  opens <- (\x -> x == 0 && open < 8) <$> bits 2
  value <- roll
  closes <- (\x -> x == 0 && (opens || open > 0)) <$> bits 2
  sign <- if terms > 1 then ([" + ", " - ", " * ", " / "] !!) . (.&. 3) <$> bits 4 else pure ""
  rest <- sheet (terms - 1) (open + fromEnum opens - fromEnum closes)
  let amount = if value .>>. 28 == 0 then "x" else show (value .>>. 8 .&. 65535)
  pure (['(' | opens] ++ amount ++ [')' | closes] ++ sign ++ rest)

type Parser = StateT String Maybe

symbol :: Char -> Parser ()
symbol c = StateT \text -> case dropWhile (== ' ') text of
  d : rest | c == d -> Just ((), rest)
  _ -> Nothing

number :: Parser Word32
number = do
  digits <- state (span isDigit . dropWhile (== ' '))
  guard (digits /= "")
  pure (foldl' (\n d -> n * 10 + fromIntegral (digitToInt d)) 0 digits)

factor, term, expression :: Word32 -> Parser Word32
factor x = x <$ symbol 'x' <|> symbol '(' *> expression x <* symbol ')' <|> number
term x = factor x >>= more
  where
    more a = (symbol '*' *> factor x >>= more . (a *)) <|> (symbol '/' *> factor x >>= divide a >>= more) <|> pure a
    divide a b = a `div` b <$ guard (b /= 0)
expression x = term x >>= more
  where
    more a = (symbol '+' *> term x >>= more . (a +)) <|> (symbol '-' *> term x >>= more . (a -)) <|> pure a

parse :: Word32 -> Int -> Int -> Word32
parse seed terms rounds = foldl' step 0 [0 .. rounds - 1]
  where
    text = evalState (sheet terms 0) seed
    step total r = total * 33 + fromMaybe 57005 (evalStateT (expression (seed + fromIntegral r) <* end) text)
    end = get >>= guard . null
