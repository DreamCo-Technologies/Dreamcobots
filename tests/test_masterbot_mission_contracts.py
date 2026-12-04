import unittest
from tools.validate_masterbot_mission_contracts import PRIORITY, validate
class MasterbotMissionContractTests(unittest.TestCase):
    def setUp(self):
        names = ["CommandCore","DreamCodeLab","DreamAIInfra","DreamAgents","DreamData","DreamResearch","DreamKnowledge","DreamBenchmark","DreamAutomation","DreamSecurity","DreamIntegration","DreamEvolution","DreamFinance","DreamProduct","DreamOperations"]
        self.registry={"divisions":[{"id":i+1,"name":n} for i,n in enumerate(names)]}
        self.rows=[]
        for i,n in enumerate(names):
            self.rows.append({"masterbot_id":i+1,"masterbot_name":n,"slug":n.lower(),"mission":"A sufficiently detailed mission for this MasterBot division.","serves":["users"],"outcome":"A measurable outcome for users and operators.","authority_boundary":"Consequential actions require explicit authorization and human review.","focus_areas":["one","two","three"],"priority":i+1,"routing":{"primary_masterbot_id":i+1,"domain_ownership":"identity_only_until_crosswalk_owner_approval"},"package":{"status":"SPEC_ONLY"}})
        self.doc={"canonical_count":65,"priority_sequence":PRIORITY,"divisions":self.rows}
        self.schema={"$id":"https://dreamco-technologies.github.io/Dreamcobots/schemas/masterbot-65-mission-contracts.schema.json"}
    def test_valid_contract_set(self):
        self.assertEqual(validate(self.doc,self.registry,self.schema),[])
    def test_duplicate_slug_rejected(self):
        self.rows[1]["slug"]=self.rows[0]["slug"]
        self.assertTrue(any("slugs must be unique" in e for e in validate(self.doc,self.registry,self.schema)))
    def test_unapproved_ownership_stays_blocked(self):
        self.rows[0]["routing"]["domain_ownership"]="approved"
        self.assertTrue(any("ownership must remain blocked" in e for e in validate(self.doc,self.registry,self.schema)))
    def test_registry_identity_mismatch_rejected(self):
        self.rows[0]["masterbot_name"]="Wrong"
        self.assertTrue(any("canonical registry" in e for e in validate(self.doc,self.registry,self.schema)))
if __name__ == "__main__": unittest.main()
