import math
import logging

# Standard Glicko mathematical scaling coefficients
Q = math.log(10) / 400
C = 34.6
ONE_OVER_PI_SQUARED = 1 / (math.pi * math.pi)

class GlickoTeam:
    def __init__(self, name, rank, rd):
        self.name = name
        self.mRank = rank
        self.mRD = rd
        self.reset_pending_matches()

    def rank(self):
        return self.mRank

    def rd(self):
        return self.mRD

    def reset_pending_matches(self):
        self.mAdjRank = 0
        self.mAdjRDSq = 0

    def add_pending_match(self, other_team, score, info=1.0):
        r = self.mRank
        ro = other_team.mRank
        rdo = other_team.mRD

        g = 1 / math.sqrt(1 + (3 * Q * Q * rdo * rdo * ONE_OVER_PI_SQUARED))
        ev = 1 / (1 + math.pow(10, g * (r - ro) / -400))

        self.mAdjRDSq += g * g * ev * (1 - ev) * info * info
        self.mAdjRank += g * (score - ev) * info

    def apply_pending_matches(self, glicko):
        rd = self.mRD
        if rd == 0: rd = 0.0001
        
        adjusted_rd_sq = 1 / (1 / (rd * rd) + Q * Q * self.mAdjRDSq)

        self.mRank += Q * adjusted_rd_sq * self.mAdjRank
        self.mRD = glicko.clamp_rd(math.sqrt(adjusted_rd_sq))

        self.reset_pending_matches()

class Glicko:
    def __init__(self):
        self.mStartingRank = 1500
        self.mStartingRD = 350
        self.mMaxRD = 350
        self.mMinRD = 35

    def set_fixed_rd(self, val):
        self.mStartingRD = val
        self.mMaxRD = val
        self.mMinRD = val
        return self

    def clamp_rd(self, rd):
        return max(self.mMinRD, min(self.mMaxRD, rd))

    def new_team(self, name, rank=None, rd=None):
        if rank is None:
            rank = self.mStartingRank
        if rd is None:
            rd = self.mStartingRD
        return GlickoTeam(name, rank, rd)

    def incremental_match(self, winning_team, losing_team, information_content=1.0):
        winning_team.add_pending_match(losing_team, 1.0, information_content)
        losing_team.add_pending_match(winning_team, 0.0, information_content)

    def finalize_matches(self, teams):
        for team in teams:
            team.apply_pending_matches(self)

    def single_match(self, winning_team, losing_team, information_content=1.0):
        self.incremental_match(winning_team, losing_team, information_content)
        self.finalize_matches([winning_team, losing_team])

class VRSEngine:
    """
    Simulates the pipeline of ranking.js evaluating historical matches to output regional standings
    """
    def __init__(self):
        self.glicko = Glicko()
        # Valve forces an RD of 75 resulting in pseudo-ELO.
        self.glicko.set_fixed_rd(75)
        self.teams = {} 

    def get_or_create_team(self, team_name, seed_rank=1500):
        # Fallback to initialize team with baseline 1500 ELO if no custom modifiers were parsed early
        if team_name not in self.teams:
            self.teams[team_name] = {
                "name": team_name,
                "glicko_team": self.glicko.new_team(team_name, rank=seed_rank),
                "matches_played": 0,
                "distinct_teams_defeated": set()
            }
        return self.teams[team_name]

    def record_match(self, team1_name, team2_name, team1_score, team2_score, information_content=1.0):
        if team1_score == team2_score:
            return # Glicko typically requires deterministic winner/loser structure here. Ties skipped for safety.
        
        t1 = self.get_or_create_team(team1_name)
        t2 = self.get_or_create_team(team2_name)
        
        t1["matches_played"] += 1
        t2["matches_played"] += 1
        
        if team1_score > team2_score:
            winner, loser = t1, t2
        else:
            winner, loser = t2, t1
            
        winner["distinct_teams_defeated"].add(loser["name"])
        
        # Valve applies sequential adjustment algorithm
        self.glicko.single_match(winner["glicko_team"], loser["glicko_team"], information_content)

    def generate_standings(self):
        """
        Sorts the active pipeline and evaluates criteria minimums to yield global rankings array!
        """
        eligible_teams = []
        for team_name, data in self.teams.items():
            # Apply Valve Ranking Criteria 
            if len(data["distinct_teams_defeated"]) > 0 and data["matches_played"] >= 5:
                eligible_teams.append({
                    "team": team_name,
                    "rank": data["glicko_team"].rank(),
                    "matches_played": data["matches_played"],
                    "wins": len(data["distinct_teams_defeated"])
                })
                
        # Sort descending by Glicko Pseudo ELO rank
        eligible_teams.sort(key=lambda t: t["rank"], reverse=True)
        return eligible_teams
